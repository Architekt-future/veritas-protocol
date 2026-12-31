"""One-shot S1 runner controller. Only public synthetic source and pinned image."""
import contextlib
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import selectors
import subprocess
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import s1_diagnostics as diag

IMAGE="docker.io/library/python@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2"
DIGEST=IMAGE.split("@")[1]
MIB=1024*1024
SHM_BYTES=8*MIB
EXTRA={"s1_host.py","s1_probe.py","S1-parent-manifest.json","S1.md","s1_unit.py","s1_diagnostics.py","S12-test-ids.json"}

def require(ok, label):
    if not ok: raise RuntimeError(label)
def bounded_run(args,timeout,limit):
    """Bound retained stdout during capture, kill/reap CLI on limit or timeout."""
    deadline=time.monotonic()+timeout
    with subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
        try:
            output=bytearray()
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout,selectors.EVENT_READ)
                while True:
                    remain=deadline-time.monotonic()
                    if remain<=0 or not sel.select(remain):raise subprocess.TimeoutExpired(args,timeout)
                    chunk=os.read(p.stdout.fileno(),min(65536,limit+1-len(output)))
                    if not chunk:break
                    output.extend(chunk)
                    require(len(output)<=limit,"docker_output_limit")
            remain=deadline-time.monotonic()
            if remain<=0:raise subprocess.TimeoutExpired(args,timeout)
            return subprocess.CompletedProcess(args,p.wait(timeout=remain),bytes(output))
        finally:
            if p.poll() is None:p.kill();p.wait()
def cmd(*args,timeout=30,check=True,limit=262144):
    p=bounded_run(["docker",*args],timeout,limit)
    if check and p.returncode: raise RuntimeError("docker_"+args[0])
    return p
def obj(*args):
    return diag.strict_json(cmd(*args).stdout)
def inspect(cid):
    return obj("inspect",cid)[0]

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def validate_export(root):
    m=diag.strict_json((root/"S1-parent-manifest.json").read_text())
    require(len(m)==48 and set(m).isdisjoint(EXTRA),"manifest_size")
    require({p.name for p in root.iterdir()}==set(m)|EXTRA,"export_members")
    require(all(p.is_file() and not p.is_symlink() for p in root.iterdir()),"export_regular")
    for n,h in m.items():
        require(git_blob((root/n).read_bytes())==h,"parent_blob")
    return len(m)

def config_ok(d,root,mem):
    h=d["HostConfig"];c=d["Config"]
    mounts=d["Mounts"]
    binds=[m for m in mounts if m["Type"]=="bind"]
    return (h["NetworkMode"]=="none" and h["ReadonlyRootfs"] is True
            and h["Privileged"] is False and h["Init"] is True
            and h["CgroupnsMode"]=="private" and h["IpcMode"]=="private"
            and type(h.get("ShmSize")) is int and h["ShmSize"]==SHM_BYTES
            and h["Memory"]==mem*MIB and h["MemorySwap"]==mem*MIB
            and h["NanoCpus"]==10**9 and h["PidsLimit"]==32
            and h["PidMode"] in ("","private") and c["User"]=="65534:65534"
            and h["CapDrop"]==["ALL"] and not h.get("CapAdd")
            and h["SecurityOpt"] in (["no-new-privileges"],["no-new-privileges=true"])
            and all(not h.get(k) for k in ("DeviceRequests","DeviceCgroupRules","GroupAdd","VolumesFrom","Links","ExtraHosts","Dns"))
            and len(binds)==1 and binds[0]["Source"]==str(root) and binds[0]["Destination"]=="/source"
            and binds[0]["RW"] is False
            and all(m["Type"] in ("bind","tmpfs") and (m["Type"]!="tmpfs" or m["Destination"]=="/tmp") for m in mounts)
            and h["Tmpfs"]=={"/tmp":"rw,noexec,nosuid,nodev,size=64m,mode=1777"}
            and h["RestartPolicy"]["Name"] in ("","no") and h["LogConfig"]["Type"]=="none"
            and not h.get("Devices") and not h.get("PortBindings") and not h.get("PublishAllPorts"))

def environment(env):
    return dict(x.split("=",1) for x in env)
@contextlib.contextmanager
def sandbox(root, image_id, image_env, mode, *args, mem=512):
    cid=cmd("create","--pull","never","--init","--network","none","--read-only",
            "--user","65534:65534","--cap-drop","ALL","--security-opt","no-new-privileges",
            "--pids-limit","32","--memory",f"{mem}m","--memory-swap",f"{mem}m","--cpus","1",
            "--cgroupns","private","--ipc","private","--shm-size","8m",
            "--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777",
            "--mount",f"type=bind,source={root},target=/source,readonly",
            "--workdir","/tmp","--env","HOME=/tmp","--env","TMPDIR=/tmp","--log-driver","none",
            "--entrypoint","/usr/local/bin/python",image_id,"-I","-B","/source/s1_probe.py",mode,*args).stdout.decode().strip()
    require(re.fullmatch(r"[a-f0-9]{64}",cid),"container_id")
    try:
        d=inspect(cid)
        require(config_ok(d,root,mem),"container_config")
        require(d["Image"]==image_id,"container_image")
        require(environment(d["Config"]["Env"])=={**image_env,"HOME":"/tmp","TMPDIR":"/tmp"},"container_env")
        yield cid
    finally:
        cmd("rm","-f",cid,timeout=30)
        require(cmd("inspect",cid,check=False).returncode!=0,"container_cleanup")

def proc(pid):
    try:
        f=Path(f"/proc/{pid}/stat").read_bytes().rsplit(b") ",1)[1].split()
        return int(f[19]),f[0]
    except (FileNotFoundError,ProcessLookupError): return None
def live(pid,start):
    a=proc(pid);return a is not None and a[0]==start and a[1] not in (b"Z",b"X",b"x")
def lifetime(root,image_id,image_env,mode):
    with sandbox(root,image_id,image_env,"lifetime") as cid:
        cmd("start",cid)
        ready=False;deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            p=cmd("exec",cid,"/usr/local/bin/python","-I","-B","-c","import pathlib;raise SystemExit(0 if pathlib.Path('/tmp/s1-lifetime.json').exists() else 1)",timeout=5,check=False)
            if p.returncode==0: ready=True;break
            time.sleep(.15)
        require(ready,"lifetime_ready")
        # Host identities only for processes returned by docker top on THIS cid.
        rows=cmd("top",cid,"-eo","pid,ppid,stat,comm").stdout.decode().splitlines()[1:]
        pids=[int(row.split()[0]) for row in rows if row.strip()]
        init=inspect(cid)["State"]["Pid"]
        require(init in pids and len(set(pids))==5,"lifetime_tree_count")
        ids=[]
        for pid in pids:
            a=proc(pid);require(a is not None and a[1] not in (b"Z",b"X",b"x"),"lifetime_live")
            ids.append((pid,a[0]))
        if mode=="supervisor":
            # Kill only self-registered supervisor inside the container.
            cmd("exec",cid,"/usr/local/bin/python","-I","-B","/source/s1_probe.py","kill-supervisor",timeout=8,check=False)
        else:
            cmd("kill","--signal","KILL",cid,timeout=8)
        code=int(cmd("wait",cid,timeout=12).stdout.decode().strip())
        d=inspect(cid)["State"]
        require(code==137 and not d["Running"] and d["Pid"]==0,"lifetime_exit")
        deadline=time.monotonic()+3
        while any(live(*i) for i in ids) and time.monotonic()<deadline: time.sleep(.02)
        require(not any(live(*i) for i in ids),"lifetime_descendant_survived")
        return {"host_identities":len(ids),"live_after":0,"exit":code}

BOOL_PROBE_KEYS=("nonroot_no_caps_seccomp","namespace_distinct","mounts_synthetic_host_canary_env","loopback_only_runner_canary_denied","tmpfs_enospc","pids_enforced","cpu_throttle_observed","ipc_private_shm_semaphore")
PROBE_CONTROLS=frozenset("""cpu_child cpu_quota cpu_throttle_not_observed environment_keys ipv4_route kernel_limits network_interfaces pid_error pids_not_enforced privilege read_only_mount runner_listener_reachable scenario_replay scratch synthetic_host_canary tmpfs_error tmpfs_not_bounded uid unexpected_write unit_report_exit unit_report_missing unit_report_schema unit_suite write_error namespace_pid namespace_net namespace_mnt namespace_cgroup namespace_ipc ipc_shm_mount ipc_shm_size ipc_shm_canary ipc_semaphore""".split())
def probe_hold_reason(label):
    return "probe_"+label if type(label) is str and label in PROBE_CONTROLS else "probe_hold"

def safe_progress(q):
    # Fixed allowlist: only booleans, known kernel limits and bounded test IDs.
    if type(q) is not dict:return {}
    safe={k:True for k in BOOL_PROBE_KEYS if q.get(k) is True}
    limits={"memory_bytes":512*MIB,"swap_bytes":0,"pids":32,"cpus":1}
    if type(q.get("kernel_cgroup_limits")) is dict and q["kernel_cgroup_limits"]==limits and all(type(v) is int for v in q["kernel_cgroup_limits"].values()):safe["kernel_cgroup_limits"]=limits
    u=q.get("unit_diagnostic")
    if diag.valid(u,diag.frozen(Path(__file__).resolve().parent)):
        safe["unit_diagnostic"]=u
    return safe

def run(root,report):
    report["parent_files"]=validate_export(root)
    # Anonymous public pull, official index digest selected in advance. No
    # mutable tag, no login, no registry credential, no retry/fallback.
    cmd("pull","--platform","linux/amd64",IMAGE,timeout=90)
    image=obj("image","inspect",IMAGE)[0]
    require(image["Os"]=="linux" and image["Architecture"]=="amd64" and any(x.endswith("@"+DIGEST) for x in image["RepoDigests"]),"image_digest")
    image_id=image["Id"];require(re.fullmatch(r"sha256:[a-f0-9]{64}",image_id),"image_id")
    env=environment(image["Config"]["Env"])
    report["image_digest"]=DIGEST
    report["image_id"]=image_id
    gateway=obj("network","inspect","bridge")[0]["IPAM"]["Config"][0]["Gateway"]
    ip=ipaddress.ip_address(gateway)
    require(ip.version==4 and ip.is_private and not ip.is_loopback,"local_bridge")
    with tempfile.TemporaryDirectory(prefix="s1-host-canary-") as d, tempfile.NamedTemporaryFile(prefix="s13-shm-canary-",dir="/dev/shm") as shm, socket.socket() as l:
        hostpath=str(Path(d)/"synthetic-host-only")
        Path(hostpath).write_text("synthetic-canary")
        shm.write(b"synthetic-shm-canary");shm.flush();os.fchmod(shm.fileno(),0o644)
        l.bind((gateway,0));l.listen(1);port=l.getsockname()[1]
        with socket.create_connection((gateway,port),timeout=2):
            c,_=l.accept();c.close()
        args={"namespaces":{n:os.readlink("/proc/self/ns/"+n) for n in ("pid","net","mnt","cgroup","ipc")},
              "bridge_ip":gateway,"bridge_port":port,"canary_file":hostpath,"shm_canary_file":shm.name,"image_env_keys":sorted(env)}
        with sandbox(root,image_id,env,"probe",json.dumps(args,separators=(",",":"))) as cid:
            p=cmd("start","-a",cid,timeout=280,check=False,limit=4096)
            require(len(p.stdout)<=4096,"probe_report_size")
            try: result=diag.strict_json(p.stdout)
            except ValueError: raise RuntimeError("probe_report_missing")
            require(type(result) is dict,"probe_schema")
            if result.get("status")!="PASS":
                report["probe_progress"]=safe_progress(result.get("progress"))
                label=result.get("control","unknown")
                raise RuntimeError(probe_hold_reason(label))
            require(p.returncode==0 and inspect(cid)["State"]["ExitCode"]==0,"probe_exit")
            expected_keys={"nonroot_no_caps_seccomp","namespace_distinct","mounts_synthetic_host_canary_env","loopback_only_runner_canary_denied","kernel_cgroup_limits","tmpfs_enospc","pids_enforced","cpu_throttle_observed","ipc_private_shm_semaphore","unit_diagnostic","unit_tests","scenario_checks","scenario_repeats","result_sha256","python","sqlite"}
            q=result["probe"]
            require(set(result)=={"status","probe"} and set(q)==expected_keys,"probe_schema")
            require(all(q[k] is True for k in BOOL_PROBE_KEYS),"probe_boolean")
            require(safe_progress(q).get("unit_diagnostic")==diag.success(),"probe_unit_diagnostic")
            require(q["unit_tests"]==185 and q["scenario_checks"]==411 and q["scenario_repeats"]==2 and q["result_sha256"]=="ef2f1e5f18d18dfdc06ea47005312ec6274e532ef969b6d77eebd9e5594f5fcb","probe_result")
            require("kernel_cgroup_limits" in safe_progress(q),"probe_limits")
            require(all(isinstance(q[k],str) and re.fullmatch(r"[0-9.]+",q[k]) for k in ("python","sqlite")),"probe_versions")
            report["probe"]=q
    with sandbox(root,image_id,env,"memory",mem=64) as cid:
        p=cmd("start","-a",cid,timeout=20,check=False)
        state=inspect(cid)["State"]
        require(state["ExitCode"]==137 and state["OOMKilled"] is True and not state["Running"],"memory_not_enforced")
        report["memory_64m_oom"]={"exit":137,"oom":True}
    report["supervisor_death"]=lifetime(root,image_id,env,"supervisor")
    report["container_kill"]=lifetime(root,image_id,env,"outer")
    report["cleanup"]=True

def main():
    report={"mode":"S1_SYNTHETIC_ISOLATED","status":"HOLD","production_authority":False}
    try:
        run(Path(sys.argv[1]).resolve(),report)
        report["status"]="PASS"
    except Exception as e:
        tag=str(e) if type(e) is RuntimeError else type(e).__name__
        report["reason"]=tag if re.fullmatch(r"[a-zA-Z0-9_]{1,90}",tag) else "unexpected_error"
    print("S1_RESULT "+json.dumps(report,sort_keys=True),flush=True)
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__": raise SystemExit(main())

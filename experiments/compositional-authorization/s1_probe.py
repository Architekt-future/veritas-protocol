"""Synthetic in-container S1 checks. Only called in disposable Docker sandbox."""
import errno
import hashlib
import io
import multiprocessing as mp
import json
import os
from pathlib import Path
import signal
import socket
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import s1_diagnostics as diag

ROOT=Path("/source")
CG=Path("/sys/fs/cgroup")
MIB=1024*1024
SHM_BYTES=8*MIB

def require(ok, label):
    if not ok: raise RuntimeError(label)

def reading(name): return (CG/name).read_text().strip()
def scalar(name): return int(reading(name))
def counters(name): return {k:int(v) for k,v in (line.split() for line in reading(name).splitlines())}

def unit_suite(root):
    # Pinned read-only cwd fixes legacy A3 child imports.
    run=subprocess.run([sys.executable,"-I","-B",str(root/"s1_diagnostics.py"),str(root)],
                       cwd=root,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"},
                       capture_output=True,timeout=150)
    try: result=diag.strict_json(run.stdout)
    except ValueError: raise RuntimeError("unit_report_missing")
    require(diag.valid(result,diag.frozen(root)),"unit_report_schema")
    require((result.get("ok") is True)==(run.returncode==0),"unit_report_exit")
    return result

def shm_mount_ok(mountinfo):
    # The Docker-managed private shm must be a single tmpfs mount; no host bind.
    matches=[]
    for line in mountinfo.splitlines():
        try:
            left,right=line.split(" - ",1)
            fields=left.split();fs=right.split()
            if fields[4]=="/dev/shm":
                matches.append(fs[0]=="tmpfs" and {"rw","nosuid","nodev","noexec"}<=set(fields[5].split(",")))
        except (ValueError,IndexError):
            return False
    return matches==[True]

def ipc_positive():
    # The same spawn-context IPC primitives used by the frozen A1 test.
    # No external process, named secret, IPC sharing or unbounded allocation.
    ctx=mp.get_context("spawn")
    gate=ctx.Event()
    q=ctx.Queue()
    try:
        require(not gate.is_set(),"ipc_semaphore")
        gate.set();require(gate.wait(.5),"ipc_semaphore")
        q.put("synthetic-ipc",timeout=1)
        require(q.get(timeout=1)=="synthetic-ipc","ipc_semaphore")
    finally:
        q.close();q.join_thread()

def ipc_preflight(host):
    require(shm_mount_ok(Path("/proc/self/mountinfo").read_text()),"ipc_shm_mount")
    st=os.statvfs("/dev/shm")
    require(st.f_frsize*st.f_blocks==SHM_BYTES,"ipc_shm_size")
    require(not Path(host["shm_canary_file"]).exists(),"ipc_shm_canary")
    try:
        ipc_positive()
    except Exception:
        raise RuntimeError("ipc_semaphore") from None

def probe(host, report):
    require(os.getuid()==os.getgid()==65534,"uid")
    status=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    require(status["NoNewPrivs"].strip()=="1" and status["Seccomp"].strip()=="2" and all(int(status[k].strip(),16)==0 for k in ("CapEff","CapPrm","CapBnd")),"privilege")
    report["nonroot_no_caps_seccomp"]=True
    for ns in ("pid","net","mnt","cgroup","ipc"):
        require(os.readlink("/proc/self/ns/"+ns)!=host["namespaces"][ns],"namespace_"+ns)
    report["namespace_distinct"]=True
    require(os.statvfs("/").f_flag&os.ST_RDONLY and os.statvfs(ROOT).f_flag&os.ST_RDONLY,"read_only_mount")
    for p in (ROOT/".s1-write-probe",Path("/.s1-write-probe")):
        try:
            with p.open("xb"): pass
        except OSError as e: require(e.errno in (errno.EROFS,errno.EACCES,errno.EPERM),"write_error")
        else: raise RuntimeError("unexpected_write")
    require(not Path(host["canary_file"]).exists() and not Path("/var/run/docker.sock").exists(),"synthetic_host_canary")
    require(set(os.environ)==set(host["image_env_keys"])|{"HOME","TMPDIR","HOSTNAME"},"environment_keys")
    require(os.environ["HOME"]==os.environ["TMPDIR"]=="/tmp" and Path.cwd()==Path("/tmp"),"scratch")
    report["mounts_synthetic_host_canary_env"]=True
    require({p.name for p in Path("/sys/class/net").iterdir()}=={"lo"},"network_interfaces")
    require(not any(line.split()[0]!="lo" for line in Path("/proc/net/route").read_text().splitlines()[1:] if line.strip()),"ipv4_route")
    # Positive in-namespace loopback and negative against runner-owned local
    # bridge listener only; no external DNS or service probes.
    with socket.socket() as l:
        l.bind(("127.0.0.1",0));l.listen(1)
        with socket.create_connection(l.getsockname(),timeout=1):
            c,_=l.accept();c.close()
    with socket.socket() as c:
        c.settimeout(1)
        try: rc=c.connect_ex((host["bridge_ip"],host["bridge_port"]))
        except OSError: rc=-1
        require(rc!=0,"runner_listener_reachable")
    report["loopback_only_runner_canary_denied"]=True
    require(scalar("memory.max")==512*MIB and scalar("memory.swap.max")==0 and scalar("pids.max")==32,"kernel_limits")
    cpu=[int(x) for x in reading("cpu.max").split()]
    require(len(cpu)==2 and cpu[0]==cpu[1] and cpu[0]>0,"cpu_quota")
    report["kernel_cgroup_limits"]={"memory_bytes":512*MIB,"swap_bytes":0,"pids":32,"cpus":1}
    # Actually exhaust a bounded, disposable tmpfs, not the host disk.
    p=Path("/tmp/s1-quota.bin");written=0;denied=False
    try:
        with p.open("wb",buffering=0) as f:
            chunk=b"q"*MIB
            for _ in range(65):
                try: written+=f.write(chunk)
                except OSError as e:
                    require(e.errno==errno.ENOSPC,"tmpfs_error");denied=True;break
    finally:
        if p.exists(): p.unlink()
    require(denied and 0<written<=64*MIB,"tmpfs_not_bounded")
    report["tmpfs_enospc"]=True
    # Bounded attempts against PIDs quota using cheap sleeping processes.
    children=[];before=counters("pids.events")["max"];denied=False
    try:
        for _ in range(40):
            try: children.append(subprocess.Popen(["/bin/sleep","15"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
            except OSError as e:
                require(e.errno==errno.EAGAIN,"pid_error");denied=True;break
        require(denied and len(children)<32 and counters("pids.events")["max"]>before,"pids_not_enforced")
    finally:
        for p in children:
            if p.poll() is None: p.kill()
        for p in children: p.wait(timeout=3)
    report["pids_enforced"]=True
    # Two bounded busy children, observe real cgroup throttle events.
    before=counters("cpu.stat")["nr_throttled"];children=[]
    try:
        code="import time\ne=time.monotonic()+2\nwhile time.monotonic()<e: pass"
        for _ in range(2): children.append(subprocess.Popen([sys.executable,"-I","-B","-c",code],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        for p in children: require(p.wait(timeout=6)==0,"cpu_child")
        require(counters("cpu.stat")["nr_throttled"]>before,"cpu_throttle_not_observed")
    finally:
        for p in children:
            if p.poll() is None: p.kill()
        for p in children: p.wait(timeout=3)
    report["cpu_throttle_observed"]=True
    ipc_preflight(host)
    report["ipc_private_shm_semaphore"]=True
    # Actual old + S01 suite. No raw stdout/diagnostics in public report.
    unit=unit_suite(ROOT)
    report["unit_diagnostic"]=unit
    require(unit==diag.success(),"unit_suite")
    report["unit_tests"]=185
    expected=(ROOT/"S01-results.json").read_bytes()
    for _ in range(2):
        run=subprocess.run([sys.executable,"-I","-B",str(ROOT/"shadow_s01.py"),"all"],capture_output=True,timeout=90)
        require(run.returncode==0 and run.stdout==expected,"scenario_replay")
    report["scenario_checks"]=411
    report["scenario_repeats"]=2
    report["result_sha256"]=hashlib.sha256(expected).hexdigest()
    report["python"]=sys.version.split()[0];report["sqlite"]=sqlite3.sqlite_version
    return report

def identity(pid):
    f=Path(f"/proc/{pid}/stat").read_bytes().rsplit(b") ",1)[1].split()
    return [pid,int(f[19]),int(f[2]),int(f[3])]

def lifetime():
    # supervisor -> same-group child -> grandchild; separate-session child.
    # No external resource; all owned processes within disposable namespace.
    ready=Path("/tmp/s1-lifetime.json")
    def child(role, detached=False):
        return subprocess.Popen([sys.executable,"-I","-B",__file__,"descendant",role],
                                start_new_session=detached,stdin=subprocess.DEVNULL)
    a=child("parent");b=child("escaped",True)
    deadline=time.monotonic()+5
    markers=[Path("/tmp/s1-"+k+".json") for k in ("parent","grandchild","escaped")]
    while not all(p.exists() for p in markers):
        require(time.monotonic()<deadline,"lifetime_markers");time.sleep(.02)
    ids=[json.loads(p.read_text()) for p in markers]
    require(ids[0][0]==a.pid and ids[2][0]==b.pid and ids[0][2]==ids[1][2] and ids[2][3]==b.pid,"lifetime_tree")
    require(ids[2][3]!=ids[0][3],"escaped_session")
    private=ready.with_suffix(".tmp");private.write_text(json.dumps({"supervisor":identity(os.getpid()),"descendants":ids}));private.replace(ready)
    time.sleep(60)
    raise RuntimeError("lifetime_not_interrupted")

def descendant(role):
    if role=="parent":
        subprocess.Popen([sys.executable,"-I","-B",__file__,"descendant","grandchild"],stdin=subprocess.DEVNULL)
    p=Path("/tmp/s1-"+role+".json");q=p.with_suffix(".tmp")
    q.write_text(json.dumps(identity(os.getpid())));q.replace(p)
    time.sleep(60)

def kill_supervisor():
    # This can only address the synthetic supervisor registered in this
    # container's scratch, never an externally provided PID or host PID.
    info=json.loads(Path("/tmp/s1-lifetime.json").read_text());pid=info["supervisor"][0]
    require(pid>1 and identity(pid)==info["supervisor"],"supervisor_identity")
    require(all(identity(x[0])==x for x in info["descendants"]),"descendant_identity")
    fd=os.pidfd_open(pid)
    try: signal.pidfd_send_signal(fd,signal.SIGKILL)
    finally: os.close(fd)

def main():
    mode=sys.argv[1]
    if mode=="probe":
        progress={}
        try:
            r=probe(json.loads(sys.argv[2]),progress)
            print(json.dumps({"status":"PASS","probe":r},sort_keys=True));return 0
        except Exception as e:
            # Only a fixed control label or exception type, no raw traceback.
            label=str(e) if type(e) is RuntimeError else type(e).__name__
            print(json.dumps({"status":"HOLD","control":label,"progress":progress}));return 1
    if mode=="lifetime": lifetime()
    elif mode=="descendant": descendant(sys.argv[2])
    elif mode=="kill-supervisor": kill_supervisor()
    elif mode=="memory":
        # Separate 64 MiB container; bounded 96 MiB allocation must be killed.
        x=bytearray(96*MIB)
        for i in range(0,len(x),4096): x[i]=1
        raise RuntimeError("memory_not_enforced")
    else: raise RuntimeError("mode")
    return 0
if __name__=="__main__": raise SystemExit(main())

"""Append-only reviewed cases and bounded offline candidate evaluation."""
import argparse, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTECTED = ("entropy", "triggered_count", "triggered_modules", "auto_witness_triggered", "advisory_only", "scope_advisories")
DIMENSIONS = {"CAUSATION", "CONSEQUENCES", "ALTERNATIVE POSITION", "SOURCE"}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def validate(path, prior=None):
    raw = Path(path).read_bytes()
    obj = json.loads(raw)
    if obj["schema"] != 1 or not obj["cases"]:
        raise ValueError("empty or unsupported ledger")
    cases = obj["cases"]
    ids = set()
    for c in cases:
        if set(c) != {"id","text","text_sha256","expected_dimensions","role","rationale","provenance"}:
            raise ValueError("case shape mismatch")
        if (c["id"] in ids or not c["id"] or not c["text"] or
            sha(c["text"].encode()) != c["text_sha256"] or
            c["role"] not in {"target","preserve"} or
            not c["rationale"] or not c["provenance"] or
            len(set(c["expected_dimensions"])) != len(c["expected_dimensions"]) or
            not set(c["expected_dimensions"]) <= DIMENSIONS):
            raise ValueError("invalid or duplicate case")
        ids.add(c["id"])
    if prior is not None:
        old, _ = validate(prior)
        if cases[:len(old)] != old:
            raise ValueError("inherited cases changed or removed")
    return cases, sha(raw)

def decide(cases, base, candidate):
    ids = {c["id"] for c in cases}
    if set(base) != ids or set(candidate) != ids:
        return "UNKNOWN", [], ["incomplete coverage"]
    improved, failures = [], []
    def valid_record(r, text):
        score = r["score"]
        verdict = {0:"Н/Д" if len(text.split()) < 20 else "КОНТЕКСТ_ПРИСУТНІЙ",.25:"МІНІМАЛЬНИЙ_КОНТЕКСТ",.5:"ЧАСТКОВИЙ_КОНТЕКСТ",.75:"НЕПОВНИЙ_КОНТЕКСТ",1:"НЕПОВНИЙ_КОНТЕКСТ"}
        return (set(r["dimensions"]) <= DIMENSIONS and len(set(r["dimensions"])) == len(r["dimensions"])
            and score == len(r["dimensions"])/4 and r["verdict"] == verdict.get(score)
            and r["advisory_only"] is True)
    for c in cases:
        i=c["id"]; b=base[i]; n=candidate[i]; expected=c["expected_dimensions"]
        try:
            if not valid_record(b,c["text"]) or not valid_record(n,c["text"]):
                failures.append(i+": invalid output")
                continue
            if any(b[k] != n[k] for k in PROTECTED):
                failures.append(i+": protected output changed")
            if n["dimensions"] != expected:
                failures.append(i+": expected dimensions not preserved")
            if b["dimensions"] != expected:
                if c["role"] != "target":
                    failures.append(i+": historical control baseline drift")
                elif n["dimensions"] == expected:
                    improved.append(i)
        except (KeyError, TypeError, ValueError):
            failures.append(i+": malformed output")
    return ("HOLD" if failures else "ELIGIBLE_FOR_REVIEW" if improved else "NO_IMPROVEMENT"), improved, failures

def git(repo, *args):
    return subprocess.check_output(["git","-C",str(repo),*args], text=True).strip()

def validate_changes(repo, baseline, candidate):
    # Disable rename detection: a rename is both a removal and an addition.
    # An inherited test must remain at its original path and blob.
    changed=set(git(repo,"diff","--no-renames","--name-only",baseline,candidate).splitlines())
    historical_tests={f for f in git(repo,"ls-tree","--name-only",baseline).splitlines()
                      if f.startswith("test_") and f.endswith(".py")}
    if changed & historical_tests:
        raise ValueError("candidate cannot rewrite inherited tests")
    if any(f != "veritas_completeness_checker.py" and not ("/" not in f and f.startswith("test_") and f.endswith(".py")) for f in changed):
        raise ValueError("candidate changes outside approved context-checker scope")

def suite_preserved(baseline, candidate):
    if not baseline["passed"] or not candidate["passed"]:
        return False
    old, new = baseline["tests"], candidate["tests"]
    if len(old) != baseline["count"] or len(new) != candidate["count"]:
        return False
    return (all(new.get(test_id)==status for test_id,status in old.items())
            and all(status == "ok" for test_id,status in new.items() if test_id not in old))


def snapshot(repo, commit, dest):
    # git archive extracts only the tracked tree of the exact selected commit.
    p = subprocess.Popen(["git","-C",str(repo),"archive",commit], stdout=subprocess.PIPE)
    try:
        subprocess.run(["tar","-xf","-","-C",str(dest)],stdin=p.stdout,check=True)
    finally:
        p.stdout.close()
    if p.wait():
        raise RuntimeError("git archive failed")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--baseline",required=True)
    parser.add_argument("--candidate",required=True)
    parser.add_argument("--ledger",type=Path,required=True)
    parser.add_argument("--prior-ledger",type=Path,required=True)
    parser.add_argument("--prior-sha256",required=True,help="trusted ledger digest from previously accepted revision")
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    args.repo=args.repo.resolve()
    cases, pin=validate(args.ledger,args.prior_ledger)
    prior_pin=sha(args.prior_ledger.read_bytes())
    if prior_pin != args.prior_sha256:
        raise ValueError("prior ledger does not match trusted pin")
    base=git(args.repo,"rev-parse",args.baseline+"^{commit}")
    cand=git(args.repo,"rev-parse",args.candidate+"^{commit}")
    report=dict(baseline=base,candidate=cand,ledger_sha256=pin,prior_ledger_sha256=prior_pin,
                gate_sha256=sha(Path(__file__).read_bytes()),probe_sha256=sha((HERE/"probe.py").read_bytes()),
                suite_probe_sha256=sha((HERE/"suite_probe.py").read_bytes()),
                case_count=len(cases),production_authority=False,scope="context checker and regression tests only")
    report.update(status="UNKNOWN",improved=[],failures=[])
    try:
        validate_changes(args.repo,base,cand)
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp); ledger=t/"frozen-ledger.json"; ledger.write_bytes(args.ledger.read_bytes())
            if sha(ledger.read_bytes()) != pin:
                raise ValueError("ledger changed")
            results=[]
            for name, commit in (("baseline",base),("candidate",cand)):
                root=t/name; root.mkdir(); snapshot(args.repo,commit,root)
                out=t/(name+".json")
                # Trusted candidate only: this is not an OS sandbox.
                subprocess.run([sys.executable,str(HERE/"probe.py"),str(root),str(ledger),str(out)],
                    env={"PATH":os.environ.get("PATH",""),"PYTHONHASHSEED":"0"},check=True,timeout=120,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                results.append(json.loads(out.read_text()))
            # Structured unittest identities and outcomes from the trusted runner,
            # not a count or human-formatted log which can mask substitutions.
            suites={}
            for name in ("baseline","candidate"):
                out=t/(name+"-suite.json")
                subprocess.run([sys.executable,str(HERE/"suite_probe.py"),str(t/name),str(out)],
                    env={"PATH":os.environ.get("PATH",""),"REQUEST_LOG":"0","PYTHONHASHSEED":"0"},
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=180)
                suites[name]=json.loads(out.read_text())
            report["regression_suite"]=suites
            if sha(ledger.read_bytes())!=pin or sha(args.prior_ledger.read_bytes())!=prior_pin:
                raise ValueError("ledger changed during evaluation")
        report["status"],report["improved"],report["failures"]=decide(cases,*results)
        report["baseline_results"],report["candidate_results"]=results
        suite=report["regression_suite"]
        if not suite_preserved(suite["baseline"],suite["candidate"]):
            report["status"]="HOLD"
            report["failures"].append("regression suite did not pass")
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as e:
        report["failures"]=[type(e).__name__+": "+str(e)]
    args.report.write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    print(report["status"],report["improved"],report["failures"])
    return 0 if report["status"]=="ELIGIBLE_FOR_REVIEW" else 1

if __name__=="__main__":
    raise SystemExit(main())

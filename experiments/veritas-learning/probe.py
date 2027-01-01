"""Trusted, offline /api/analyze probe. Execute only approved Python checkouts."""
import json, os, sys
from pathlib import Path
from unittest.mock import patch

def run(root, source, output):
    sys.path.insert(0, str(Path(root).resolve()))
    os.chdir(root)
    cases = json.loads(Path(source).read_text())["cases"]
    # No keys, background jobs, database writes, external sockets or model calls.
    with patch.dict(os.environ, {"REQUEST_LOG": "0"}, clear=True), \
         patch("socket.socket.connect", side_effect=RuntimeError("offline probe")):
        with patch("threading.Thread.start"):
            import app
        with patch.object(app.engine, "context_engine", None), patch.object(app, "log_analysis"):
            client = app.app.test_client()
            records = {}
            for case in cases:
                text = case["text"]
                response = client.post("/api/analyze", json={"text": text})
                if response.status_code != 200:
                    raise RuntimeError(f"{case['id']}: HTTP {response.status_code}")
                data = response.get_json()
                if data["article_text"] != text:
                    raise RuntimeError("input changed")
                ctx = data["context_completeness"]
                records[case["id"]] = {
                    "dimensions": sorted(x["dimension_en"] for x in ctx["missing_dimensions"]),
                    "scope_advisories": ctx["scope_advisories"],
                    "score": ctx["score"], "verdict": ctx["verdict"],
                    "advisory_only": ctx["is_advisory_only"],
                    "entropy": data["entropy"],
                    "triggered_count": data["triggered_count"],
                    "triggered_modules": data["triggered_modules"],
                    "auto_witness_triggered": data["auto_witness_triggered"],
                }
    Path(output).write_text(json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2))

if __name__ == "__main__":
    run(*sys.argv[1:])

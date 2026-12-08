"""Exercise the battery fixture through the real journal, then exit abruptly."""
import os
from pathlib import Path
import sys

from bench import Case, run, simulated_policy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiment-log"))
from case_events import CaseWriter

SMOKE_TAG = "refs/tags/luna-planning-case-log-smoke-v1"
INTERRUPTED = 79


def main():
    if (os.environ.get("GITHUB_REF") != SMOKE_TAG or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("ANTHROPIC_API_KEY")):
        raise RuntimeError("Refused non-smoke run or model credential.")
    writer = CaseWriter()
    writer.probe()
    rows = run(Case(8, "chain", 10, True, False), simulated_policy(None))
    for row in rows:
        turn = row["turn"]
        # The harness keeps full local traces. Only normalized step values cross the wire.
        event = (f"battery-smoke-t{turn:02d}", "synthetic-battery", "choice",
                 ("bank", "wait", "bank")[turn] if turn < 3 else row["action"],
                 row["action"], "scored")
        if not writer.append(*event):
            raise RuntimeError("Unexpected old event in first smoke attempt.")
        if turn == 0 and writer.append(*event):
            raise RuntimeError("The journal did not suppress a duplicate.")
        if turn == 2:
            print("Three writes acknowledged; simulated abrupt stop now.", flush=True)
            os._exit(INTERRUPTED)
    raise RuntimeError("Smoke did not interrupt at the intended point.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as err:
        sys.exit(str(err))

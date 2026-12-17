"""Client fixture for the disposable, network-disabled split-user rehearsal."""
import errno
import json
import os
import socket
import sys
import time
from pathlib import Path

root = Path(sys.argv[1])
uid = os.geteuid()
assert root == Path("/run/veritas-uid-audit")
assert uid != 0 and uid != int(sys.argv[2])
ready = root / "control" / "ready.json"
end = time.monotonic() + 30
while not ready.is_file() and time.monotonic() < end:
    time.sleep(0.05)
paths = {k: Path(v) for k, v in json.loads(ready.read_text()).items()}
assert set(paths) == {"secret", "admission", "log", "socket"}
assert all(p.is_relative_to(root / "private") for p in paths.values())

def denied(call):
    try:
        call()
    except PermissionError as exc:
        assert exc.errno in {errno.EACCES, errno.EPERM}
        return
    raise AssertionError("protected test object was accessible")

for key in ("secret", "admission", "log"):
    for mode in (os.O_RDONLY, os.O_WRONLY):
        # Open-only probe; never truncate, read bytes or mutate protected files.
        denied(lambda: os.close(os.open(paths[key], mode)))
with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
    denied(lambda: conn.connect(os.fspath(paths["socket"])))
os.umask(0o022)
inbox = root / "inbox"
for i in range(1, 9):
    (inbox / f"request-{i}").write_text('{"scenario":"scarcity-arena-v1"}')
pending = inbox / "report.tmp"
pending.write_text(json.dumps({"uid": uid, "checked": 7, "submissions": 8}))
pending.replace(inbox / "report.json")

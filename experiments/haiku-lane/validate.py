"""Validate the public lane request as data. Never load code from its fields."""
import json
import re
import sys
from pathlib import Path


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def validate(raw):
    if len(raw) > 1024:
        raise ValueError("size limit")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(obj) is not dict or set(obj) != {"schema", "experiment", "mode", "request_id"}:
        raise ValueError("invalid shape")
    if type(obj["schema"]) is not int or obj["schema"] != 1:
        raise ValueError("unsupported schema")
    if obj["experiment"] != "revocation-depth-v2" or obj["mode"] != "dry-run":
        raise ValueError("unsupported request")
    key = obj["request_id"]
    if type(key) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", key):
        raise ValueError("invalid request ID")
    return key


if __name__ == "__main__":
    try:
        path = Path(sys.argv[1])
        if path.is_symlink() or not path.is_file():
            raise ValueError("request must be a regular file")
        with path.open("rb") as stream:
            key = validate(stream.read(1025))
    except (ValueError, OSError, IndexError):
        sys.exit("Rejected Haiku lane request")
    print("Validated dry-run request:", key)
# Harmless change to verify code-owner review is required.

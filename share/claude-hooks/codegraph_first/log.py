import json
import os
import time

from codegraph_first.config import LOG


def log(kind, d, pattern, extra=None):
    if os.environ.get("CODEGRAPH_FIRST_TEST"):
        return
    try:
        rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": kind, "agent": d.get("agent_type") or "session",
               "cwd": d.get("cwd"), "pattern": pattern}
        rec.update(extra or {})
        with open(LOG, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    except OSError:
        pass

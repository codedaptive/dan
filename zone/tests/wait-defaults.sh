#!/bin/bash
# The seconds zone-tool waits. --wait auto is the shell limit (BASH_DEFAULT_TIMEOUT_MS) less a minute, at least 30 s,
# else 100 s; a number is itself. job wait with no --max waits as auto when a limit is set, else 540 s, not under
# 30 s (Bob, 2026-11-05); --max wins. Each row: what it proves, BASH_DEFAULT_TIMEOUT_MS (None: unset), call, seconds.
HERE=$(cd "$(dirname "$0")/../.." && pwd)
exec /opt/homebrew/bin/python3 -I - "$HERE" <<'PY'
import importlib.machinery, importlib.util, os, sys
here = sys.argv[1]
sys.path[:0] = [f"{here}/share", f"{here}/zone"]
loader = importlib.machinery.SourceFileLoader("zone_tool_entry", f"{here}/bin/zone-tool")
zt = importlib.util.module_from_spec(importlib.util.spec_from_loader("zone_tool_entry", loader))
loader.exec_module(zt)
from zone_tool.wait_seconds import wait_seconds
got = []
def patch(name, value):
    """Set name on the entry and on every zone_tool.* module that holds it: each binds its own copy."""
    for m in [zt, *(m for k, m in list(sys.modules.items()) if k.startswith("zone_tool.") and hasattr(m, name))]:
        setattr(m, name, value)
patch("wait_job", lambda q, t, secs: (got.append(secs) or (0, None)))
patch("queue_dir", lambda: "/nonexistent")
def job_wait(*args):
    got.clear()
    zt.cmd_job_wait(["20261105-000000-abcdef", *args])
    return got[0] if got else None
fail = 0
for label, limit, call, want in (
        ("auto, no shell limit known", None, lambda: wait_seconds("auto"), 100.0),
        ("auto, 30 minutes less 60 s", "1800000", lambda: wait_seconds("auto"), 1740.0),
        ("auto, 200 s less 60 s", "200000", lambda: wait_seconds("auto"), 140.0),
        ("auto, a short limit: the floor of 30", "60000", lambda: wait_seconds("auto"), 30.0),
        ("auto, a nonnumeric limit", "soon", lambda: wait_seconds("auto"), 100.0),
        ("a number is itself", None, lambda: wait_seconds("5"), 5.0),
        ("job wait default, a 30-minute limit", "1800000", job_wait, 1740.0),
        ("job wait default, no limit set", None, job_wait, 540),
        ("job wait --max wins", "1800000", lambda: job_wait("--max", "120"), 120.0)):
    if limit is None:
        os.environ.pop("BASH_DEFAULT_TIMEOUT_MS", None)
    else:
        os.environ["BASH_DEFAULT_TIMEOUT_MS"] = limit
    val = call()
    fail |= val != want
    print(f"  {'PASS' if val == want else 'FAIL'} {label}: {val}" + ("" if val == want else f" (wanted {want})"))
sys.exit(fail)
PY

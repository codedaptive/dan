#!/bin/bash
# zone-tool job wait blocks for the session's Bash limit less a minute by default, not 540 s (Bob, 2026-11-05);
# 540 s when no limit is set, never under 30 s.
HERE=$(cd "$(dirname "$0")/../.." && pwd)
exec /opt/homebrew/bin/python3 -I - "$HERE" <<'PY'
import importlib.machinery, importlib.util, os, sys
here = sys.argv[1]
def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader); m = importlib.util.module_from_spec(spec); loader.exec_module(m); return m
sys.path[:0] = [f"{here}/share", f"{here}/zone"]
zt = load("zone_tool_entry", f"{here}/bin/zone-tool")
def patch(name, value):
    """Set name on the entry and on every zone_tool.* module that holds it: each binds its own copy."""
    for m in [zt, *(m for k, m in list(sys.modules.items()) if k.startswith("zone_tool.") and hasattr(m, name))]:
        setattr(m, name, value)
got = []
patch("wait_job", lambda q, t, secs: (got.append(secs) or (0, None)))
patch("queue_dir", lambda: "/nonexistent")
fail = 0
def check(label, want, val):
    global fail
    ok = val == want; fail |= not ok
    print(f"  {'PASS' if ok else 'FAIL'} {label}: {val}" + ("" if ok else f" (wanted {want})"))
T = "20261105-000000-abcdef"
for env, want_zt, label in (("1800000", 1740.0, "30-minute limit"), (None, 540, "no limit set"),
                            ("60000", 30.0, "1-minute limit (floor 30 s)")):
    if env is None: os.environ.pop("BASH_DEFAULT_TIMEOUT_MS", None)
    else: os.environ["BASH_DEFAULT_TIMEOUT_MS"] = env
    got.clear()
    try: zt.cmd_job_wait([T])
    except SystemExit: pass
    check(f"job wait default, {label}", want_zt, got[0] if got else None)
os.environ["BASH_DEFAULT_TIMEOUT_MS"] = "1800000"; got.clear()
zt.cmd_job_wait([T, "--max", "120"]); check("job wait --max still wins", 120.0, got[0] if got else None)
sys.exit(fail)
PY

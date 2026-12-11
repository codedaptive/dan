#!/bin/bash
# zone/tests/rt-no-wake.sh: check the codeteam-rt command surface and importable helpers.
# 1. `--help` does not mention wake and lists watch, send, register, tick, sweep and status.
# 2. Loaded by path the way bin/codeteam's _rt() loads it, alive, precise_kill, proc_command, wait_gone
#    and compact_count are callable.
# 3. The same load: cmd_watch, cmd_send, cmd_register, cmd_tick, cmd_sweep, cmd_status and make_target
#    are callable.
# 4. The load does not run main(), which is guarded by __name__: it returns with no subcommand in argv.
# Bytecode goes to the scratch dir (PYTHONPYCACHEPREFIX), so no __pycache__ lands in bin/.
set -u
here="$(cd "$(dirname "$0")/../.." && pwd)"
rt="$here/bin/codeteam-rt"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
unset CODETEAM_REGISTRY
export PYTHONPYCACHEPREFIX="$tmp/pycache"
py=/opt/homebrew/bin/python3
[ -x "$py" ] || py=python3
fail=0

help="$("$py" "$rt" --help 2>&1)"; hcode=$?
case "$help" in *wake*) wake_listed=1;; *) wake_listed=0;; esac
missing=""
for c in watch send register tick sweep status; do
  case "$help" in *"$c"*) ;; *) missing="$missing $c";; esac
done
if [ "$hcode" = 0 ] && [ "$wake_listed" = 0 ] && [ -z "$missing" ]; then
  echo "ok   --help has no wake and lists watch, send, register, tick, sweep and status"
else echo "FAIL --help: exit $hcode, wake listed=$wake_listed, not listed:$missing"; fail=1; fi

"$py" - "$rt" <<'PY' || fail=1
import importlib.util
import sys
from importlib.machinery import SourceFileLoader

path = sys.argv[1]
sys.argv = [path]
spec = importlib.util.spec_from_loader("codeteam_rt", SourceFileLoader("codeteam_rt", path))
rt = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(rt)
except SystemExit as e:
    print(f"FAIL loading by path ran main() and exited {e.code}")
    sys.exit(1)
print("ok   loading by path does not run main()")

RT_HELPERS = ("alive", "precise_kill", "proc_command", "wait_gone", "compact_count")
COMMANDS = ("cmd_watch", "cmd_send", "cmd_register", "cmd_tick", "cmd_sweep", "cmd_status", "make_target")
failures = []


def report(ok, good, problem):
    print(f"ok   {good}" if ok else f"FAIL {problem}")
    if not ok:
        failures.append(problem)


def not_callable(names):
    return [n for n in names if not callable(getattr(rt, n, None))]


missing = not_callable(RT_HELPERS)
report(not missing, "the five _rt() helpers are callable", f"missing: {' '.join(missing)}")
missing = not_callable(COMMANDS)
report(not missing, "cmd_watch, cmd_send, cmd_register, cmd_tick, cmd_sweep, cmd_status and make_target are callable",
       f"missing: {' '.join(missing)}")
sys.exit(1 if failures else 0)
PY

exit $fail

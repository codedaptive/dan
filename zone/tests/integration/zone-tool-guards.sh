#!/bin/bash
# zone-tool's test guards (Bob, 2026-11-06): the type-check first, no whole rerun straight after a FAIL that names a path, and a
# budget of whole runs per request worktree. Exercises guard_run directly: nothing is queued.
set -u
HERE=$(cd "$(dirname "$0")/../../.." && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
export GIT_CEILING_DIRECTORIES="$W"
R="$W/team-x/workcrews/a/requests/agent-1"; mkdir -p "$R/pk/A"
cd "$R" && git init -q && echo a > pk/A/a.rs && printf 'check:\n\t@test ! -f BROKEN || { echo "error[E0425]: cannot find value"; exit 1; }\n' > Makefile
git add -A && git -c user.email=t@t -c user.name=t commit -qm init
# CODETEAM_LANDING=1 or a buildq ticket makes guard_run stand aside, and ZONE_CHECK=0 turns its check off: a run
# from inside a landing or a queued job must not pass them on to the guards under test.
# An outer ccjin manifest (CODETEAM_MANIFEST) sends zone-tool down the ccjin path; the scratch repos test the other one.
unset ZONE_CHECK_CMD ZONE_CHECK ZONE_WHOLE_BUDGET CODETEAM_BUILDQ_TICKET CODETEAM_LANDING CODETEAM_MANIFEST
/opt/homebrew/bin/python3 - "$HERE/bin/zone-tool" "$R" <<'PY'
import contextlib, io, json, sys, os
from pathlib import Path
repo = Path(sys.argv[1]).resolve().parents[1]
sys.path[:0] = [str(repo / "share"), str(repo / "zone"), str(repo / "lib")]
from zone_tool.cmd_grant import cmd_grant
from zone_tool.code_hash import code_hash
from zone_tool.git_dir import git_dir
from zone_tool.guard_run import guard_run
from zone_tool.record_path import record_path
from zone_tool.snapshot import snapshot
root = Path(sys.argv[2]); os.chdir(root); fail = 0
def h(): return code_hash(root, None, snapshot(root))
def t(label, cond):
    global fail
    print(("  PASS " if cond else "  FAIL ") + label); fail |= not cond
def rec(key, result, time):
    record_path(root, key).write_text(json.dumps({"key": key, "result": result, "time": time, "tail": ["FAIL pk/A/a.rs (exit 1)"]}))
t("clean check, first whole run: allowed", guard_run(root, "one pk/A", h(), False) is None)
(root / "BROKEN").write_text("x")
r = guard_run(root, "one pk/A", h(), False)
t("check fails: refused, with the check's verdict", r and "REFUSED" in r and "E0425" in r)
t("check fails: a filtered run is refused too", "REFUSED" in (guard_run(root, "one pk/A --filter X", h(), False) or ""))
t("joining an identical queued job is never refused", guard_run(root, "one pk/A", h(), True) is None)
(root / "BROKEN").unlink()
rec("one pk/A", "FAIL", "2026-11-06T10:00:00-06:00")
r = guard_run(root, "one pk/A", h(), False)
t("whole rerun after a whole FAIL, no filtered pass since: refused", r and "FAILED" in r)
t("a filtered run of the failing tests is allowed", guard_run(root, "one pk/A --filter X", h(), False) is None)
rec("one pk/A --filter X", "PASS", "2026-11-06T10:05:00-06:00")
t("after the filtered pass, the whole run is allowed", guard_run(root, "one pk/A", h(), False) is None)
rec("one pk/A", "PASS", "2026-11-06T10:10:00-06:00")
for i in range(2): guard_run(root, "one pk/A", h(), False)
r = guard_run(root, "one pk/A", h(), False)
t("fifth whole run in a request worktree: refused (budget 4)", r and "used its 4 whole runs" in r)
t("the budget refusal names its clearing command", r and f"zone-tool grant {root} pk/A --reason" in r)
t("filtered runs are not counted against the budget", guard_run(root, "one pk/A --filter Y", h(), False) is None)
cmd_grant([str(root), "one", "pk/A", "--reason", "review round 3"])
t("after a grant: one more whole run", guard_run(root, "one pk/A", h(), False) is None)
t("and then refused again", "REFUSED" in (guard_run(root, "one pk/A", h(), False) or ""))
cmd_grant([str(root), "pk/A", "--reason", "review round 4"])
t("a grant by DIR: one more whole run", guard_run(root, "one pk/A", h(), False) is None)
for label, directory, listed in [
    ("no match lists short keys", "pk/Z", ["counted whole-run keys:", "  pk/A"]),
    ("several matches list full keys", "pk/A", ["  one pk/A", "  one pk/A owns=a"]),
]:
    if directory == "pk/A":
        guard_run(root, "one pk/A owns=a", h(), False)
    guard_file = git_dir(root) / "codeteam-test-guards.json"
    before = guard_file.read_bytes()
    err = io.StringIO(); code = None
    try:
        with contextlib.redirect_stderr(err):
            cmd_grant([str(root), directory, "--reason", "x"])
    except SystemExit as exc:
        code = exc.code
    t(label, code == 2 and guard_file.read_bytes() == before
      and all(line in err.getvalue().splitlines() for line in listed))
os.environ["ZONE_CHECK"] = "0"; (root / "BROKEN").write_text("x")
t("ZONE_CHECK=0 turns the check off", "type-check" not in (guard_run(root, "one pk/B", h(), False) or ""))
sys.exit(fail)
PY

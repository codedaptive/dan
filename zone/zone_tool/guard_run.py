"""The test guards on a job submit: None to go ahead, or the refusal text."""
import os

from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool._key_env import _key_env
from zone_tool._key_parts import _key_parts
from zone_tool._zone_dir import _zone_dir
from zone_tool.guards_write_back import guards_write_back
from zone_tool.key_short import key_short
from zone_tool.read_record import read_record
from zone_tool.run_check import run_check
from zone_tool.whole_rerun_clears import whole_rerun_clears

# ---------------------------------------------------------------- test guards (Bob, 2026-11-06)
# A day of the queue (zone-audit, 2026-11-06): lanes kept to their zones, but reran their whole zone after every small
# edit: about 36 of 79 whole-zone hours were reruns on a worktree that had already passed, and 12 more were whole
# reruns straight after a FAIL. Three guards, on every `zone-tool job submit` that would run (an answer from a record
# is free and never guarded):
#   1. the type-check first: the manifest's ZONE_CHECK_CMD when set, else the product's `make check`, must be clean on
#      this code, else the run is refused (exit 5) with the check's errors. ZONE_CHECK_CMD gets DIR's paths as
#      arguments; for a root DIR, the CODETEAM_OWNS matches (none matched: skipped, counted clean; owns empty: no
#      arguments). `make check` gets DIR in its environment. ZONE_CHECK=0, or neither a check target nor
#      ZONE_CHECK_CMD, means no gate. One result is kept per scope (DIR, plus CODETEAM_OWNS at the root and a group
#      other than unit) for the current tree hash and check command; only a clean result is reused. A key with no
#      DIR checks the lane's zone (D354).
#   2. after a whole-zone FAIL whose failure lines (test-one's FAIL, pytest's FAILED and ERROR, read from the run's
#      whole log and its last lines) or failing_files name an existing path under DIR, the next whole run of that
#      DIR waits for a pass in the same groups of any filtered run of DIR or of one of those named paths, a whole
#      pass of a wider DIR, or every test file the failure named deleted (whole_rerun_clears, lane_whole_unlocked). A FAIL
#      with no failure line names every existing path among the words of its last lines and its failing_files. A
#      FAIL that names no existing path under DIR does not lock, since no exact clearing command can be printed.
#   3. a request worktree gets ZONE_WHOLE_BUDGET (default 4) whole runs per key (its DIR, owns= where the repo has no
#      makefile, and group/env words); past that, refused. The coordinator can grant more with
#      `zone-tool grant <worktree> <DIR> [group/test-group/env words] --reason TEXT` (logged in the guard file).


def guard_run(root, key, tree_hash, joined):
    """None to go ahead, or the refusal text. `joined`: an identical job is already queued (joining it is free).
    A joined job, a job the queue is running (CODETEAM_BUILDQ_TICKET) and a landing return None at once.
    Unless one of those returns first, a damaged guard file raises (_guards_load_strict) before any check runs."""
    if joined or os.environ.get("CODETEAM_BUILDQ_TICKET") or os.environ.get("CODETEAM_LANDING") == "1":
        return None                 # the landing gate (codeteam-land) runs its own type check and bisects by design
    g = _guards_load_strict(root)
    _, d, filters = _key_parts(key)
    # A key with no DIR (the zone suite, or a product's own suite key) checks the lane's zone, not the whole repo.
    ok, tail, shown = run_check(root, d if d is not None else _zone_dir(), tree_hash, g)
    guards_write_back(root, g)
    if ok is False:
        return ("\n".join([
            f"zone-test: REFUSED: `{shown}` fails on this code, and you asked for a test run anyway.",
            "  A test run on code that does not type-check burns a build slot to tell you what the check already",
            "  says in seconds. Run the check after every batch of edits and get it clean BEFORE you ask for tests;",
            "  that is your job, not the test queue's. Its errors:",
            *[f"  | {l}" for l in tail],
            "  Fix these, then run the check until it is clean, and submit the tests again. The check:",
            f"  {_key_env(key)}make zone-check" + (f" DIR={d}" if d is not None else ""),
        ]))
    if d is None:
        return None
    # A DIR that is one test file is already the narrow run (#1854): only a folder is a whole run.
    whole = not filters and (root / d).is_dir()
    in_request = "/requests/" in str(root) or "/wo/" in str(root)        # v5 work order trees get the budget too
    if whole:
        rec = read_record(root, key)
        clears = whole_rerun_clears(root, key, d, rec) if rec and rec.get("result") == "FAIL" else []
        if clears:
            return ("\n".join([
                f"zone-test: REFUSED: the last whole run of {d} FAILED, and no run of the failing tests has passed since.",
                "  Fix every failure it lists in one round, get `make zone-check` clean, then run only the failing tests;",
                "  the whole zone runs once after they pass. The failing run's last lines:",
                *[f"  | {l}" for l in (rec.get("tail") or [])[-20:]],
                f"  Any one of these passing clears it (or, in the same groups, any filtered run of {d} or a whole run of a DIR above it):",
                *[f"  {c}" for c in clears],
            ]))
        if in_request:
            budget = int(os.environ.get("ZONE_WHOLE_BUDGET", "4")) + int(g["grants"].get(key, 0))
            used = int(g["whole"].get(key, 0))
            if used >= budget:
                return ("\n".join([
                    f"zone-test: REFUSED: this request worktree has used its {budget} whole runs of {d}.",
                    "  Whole-zone runs are for the baseline, the final set and a review round, not for checking each",
                    "  edit. Batch your changes, keep the type-check (`make zone-check`) clean, and run only the tests your change touches",
                    "  (a filter; `codegraph affected <files> -p <worktree>` names them). If the whole zone really must",
                    "  run again, return to your coordinator with the records: it can grant one more with",
                    f"  zone-tool grant {root} {key_short(key)} --reason <why>",
                ]))
            g["whole"][key] = used + 1
            guards_write_back(root, g)
    return None

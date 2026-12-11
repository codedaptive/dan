"""The test guards on a job submit: None to go ahead, or the refusal text."""
import os

from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool._key_env import _key_env
from zone_tool._key_parts import _key_parts
from zone_tool._zone_dir import _zone_dir
from zone_tool.check_could_not_run import CHECK_COULD_NOT_RUN
from zone_tool.could_not_run_refusal import CouldNotRunRefusal
from zone_tool.guards_write_back import guards_write_back
from zone_tool.jin_team import jin_team
from zone_tool.key_short import key_short
from zone_tool.read_record import read_record
from zone_tool.run_check import run_check
from zone_tool.whole_rerun_clears import whole_rerun_clears


def guard_run(root, key, tree_hash, joined):
    """None to go ahead, or the refusal text. `joined`: an identical job is already queued (joining it is free).
    A joined job, a job the queue is running (CODETEAM_BUILDQ_TICKET), a landing and a ccjin team (jin_team) return
    None at once: on a ccjin team no type check, whole-rerun lock or whole-run budget guards a run, and the guard
    file is neither read nor written. Unless one of those returns first, a damaged guard file raises
    (_guards_load_strict) before any check runs. Then the type check (_check_refusal); then, for a whole run (a
    folder DIR with no filter words), the lock after a whole FAIL (whole_rerun_clears), and in a request worktree
    (/requests/ or /wo/ in its path) the budget of whole runs (_budget_refusal)."""
    if (joined or os.environ.get("CODETEAM_BUILDQ_TICKET") or os.environ.get("CODETEAM_LANDING") == "1"
            or jin_team(os.environ)):
        return None
    g = _guards_load_strict(root)
    _, d, filters = _key_parts(key)
    if refusal := _check_refusal(root, key, d, tree_hash, g):
        return refusal
    if d is None or filters or not (root / d).is_dir():
        return None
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
    if "/requests/" in str(root) or "/wo/" in str(root):
        return _budget_refusal(root, key, d, g)
    return None


def _check_refusal(root, key, d, tree_hash, g):
    """The type check's refusal when it fails or could not run, or None when it is clean or not gated. A
    key with no DIR (the zone suite, or a product's own suite key) checks the lane's zone, not the whole repo."""
    ok, tail, shown = run_check(root, d if d is not None else _zone_dir(), tree_hash, g)
    guards_write_back(root, g)
    if ok is CHECK_COULD_NOT_RUN:
        return CouldNotRunRefusal("\n".join([
            f"zone-test: REFUSED: `{shown}` could not run (it exited 5). This is not a failure of the code, and no check",
            "  result was kept. The check's verdict:",
            *[f"  | {l}" for l in tail],
            "  Submit the tests again once the check can run.",
        ]))
    if ok is not False:
        return None
    return ("\n".join([
        f"zone-test: REFUSED: `{shown}` fails on this code, and you asked for a test run anyway.",
        "  A test run on code that does not type-check burns a build slot to tell you what the check already",
        "  says in seconds. Run the check after every batch of edits and get it clean BEFORE you ask for tests;",
        "  that is your job, not the test queue's. Its verdict:",
        *[f"  | {l}" for l in tail],
        "  Fix these, then run the check until it is clean, and submit the tests again. The check:",
        f"  {_key_env(key)}make zone-check" + (f" DIR={d}" if d is not None else ""),
    ]))


def _budget_refusal(root, key, d, g):
    """The budget's refusal once key has used its whole runs (ZONE_WHOLE_BUDGET, default 4, plus its
    grants), else None, adding this run to key's count in the guard file."""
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

"""The test guards on a job submit: None to go ahead, or the refusal text."""

from dan.model.errors import CouldNotRunRefusal
from dan.zone._guards_load_strict import _guards_load_strict
from dan.zone._key_env import _key_env
from dan.zone._key_parts import _key_parts
from dan.zone._zone_dir import _zone_dir
from dan.zone.check_could_not_run import CHECK_COULD_NOT_RUN
from dan.zone.guards_write_back import guards_write_back
from dan.zone.jin_team import jin_team
from dan.zone.job_held import job_held
from dan.zone.key_short import key_short
from dan.zone.read_record import read_record
from dan.zone.run_check import run_check
from dan.zone.storage import is_dir
from dan.zone.whole_rerun_clears import whole_rerun_clears


def guard_run(root, key, tree_hash, joined, *, ports):
    """None to go ahead, or the refusal text. `joined`: an identical job is already queued (joining it is free).
    A joined job, a landing, a job the queue is running whose ticket this process holds (job_held), and a ccjin
    team (jin_team) return None at once: on a ccjin team no type check, whole-rerun lock or whole-run budget
    guards a run, and the guard file is neither read nor written. Unless one of those returns first, a damaged
    guard file raises (_guards_load_strict) before any check runs. Then the type check (_check_refusal); then,
    for a whole run (a folder DIR with no filter words), the lock after a whole FAIL (whole_rerun_clears), and
    in a request worktree (/requests/ or /wo/ in its path) the budget of whole runs (_budget_refusal)."""
    if (joined or ports.env.get("CODETEAM_LANDING") == "1" or job_held(ports.env, ports=ports)
            or jin_team(ports.env, ports=ports)):
        return None
    g = _guards_load_strict(root, ports=ports)
    _, d, filters = _key_parts(key)
    if refusal := _check_refusal(root, key, d, tree_hash, g, ports=ports):
        return refusal
    if d is None or filters or not is_dir(root / d, ports=ports):
        return None
    rec = read_record(root, key, ports=ports)
    clears = whole_rerun_clears(root, key, d, rec, ports=ports) if rec and rec.get("result") == "FAIL" else []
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
        return _budget_refusal(root, key, d, g, ports=ports)
    return None


def _check_refusal(root, key, d, tree_hash, g, *, ports):
    """The type check's refusal when it fails or could not run, or None when it is clean or not gated. A
    key with no DIR (the zone suite, or a product's own suite key) checks the lane's zone, not the whole repo."""
    ok, tail, shown = run_check(root, d if d is not None else _zone_dir(ports=ports), tree_hash, g, ports=ports)
    guards_write_back(root, g, ports=ports)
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


def _budget_refusal(root, key, d, g, *, ports):
    """The budget's refusal once key has used its whole runs (ZONE_WHOLE_BUDGET, default 4, plus its
    grants), else None, adding this run to key's count in the guard file."""
    budget = int(ports.env.get("ZONE_WHOLE_BUDGET", "4")) + int(g["grants"].get(key, 0))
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
    guards_write_back(root, g, ports=ports)
    return None

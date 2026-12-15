from __future__ import annotations

import json
from functools import partial
from pathlib import Path

from dan.landing.folders.receipts import receipt_files, receipts_file_set
from dan.landing.landing.workspace import Lock, team_env
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .check import check_at
from .commands import checked
from .disk import disk_check


def tree_receipts(ports: LandingPorts, clone: Path, C: str) -> dict[str, bytes]:
    """{path: content} for every file under validation/jin/ in commit C's tree, read from git in clone (ls-tree, then
    show for each): the tested commit's side of G9's receipts file set, in receipt_files' form, so receipts_file_set
    compares it with the clone's disk after the run (SPEC-tatertot-stage5 §2, "A receipts file set")."""
    names = git(ports, clone, "ls-tree", "-r", "-z", "--name-only", C, "--", "validation/jin").stdout.split("\0")
    return {name: checked(ports.proc, ["git", "-C", str(clone), "show", f"{C}:{name}"]).stdout
            for name in names if name}


def ccjin_validation_runs(ports: LandingPorts, team: Team, a: dict, C: str, ccjin: str) -> dict | str:
    """G9's ccjin runs in tier a's clone, checked out at C, each with the team env for its own level's test group
    (team_env) and the tier's remote_env: `ccjin run --level integration`, then `ccjin run --level validation`, each
    path-less and only when `ccjin status --level <level> --json` there lists a check or a problem (ccjin_has_checks,
    path None). ccjin answers unchanged checks from their receipts and runs the fresh, stale, failed or disputed ones;
    no check at any other level runs (SPEC-tatertot-stage5 §2 G9). Both levels' status is asked before anything runs,
    so a could-not-start line from either is returned instead, with nothing run. Returns {"integration": its exit
    code, or "no checks" when it was not called, "validation": the same}. Each run's output is appended to
    land-check's log of C, where a failure's lines are read from (kept_failure_lines)."""
    clone = Path(a["path"])
    levels = ("integration", "validation")
    # Each run carries its own level's group (SPEC-tatertot-stage5 §2 G9, "The environment"): the integration run
    # CODETEAM_TEST_GROUP=integration, the validation run =validation. An integration check gated on the integration
    # group would skip, and pass, under the validation group.
    env = {level: dict(team_env(ports, team, level), **a.get("remote_env", {})) for level in levels}
    checks = {level: ports.ccjin_has_checks(ccjin, level, None, clone, env[level]) for level in levels}
    if unreadable := [answer for answer in checks.values() if isinstance(answer, str)]:
        return unreadable[0]

    def ccjin_run(level: str) -> int:
        return ports.receipts.capture(str(clone), ["run", "--level", level], env=env[level],
                              stdin=None, log=str(ports.home / "land-check-logs" / f"{C}.log")).returncode

    return {level: ccjin_run(level) if checks[level] else "no checks" for level in levels}


def ccjin_validate(ports: LandingPorts, team: Team, a: dict, C: str) -> dict:
    """G9's validation of C on a ccjin team. A remote tier runs its own suite there, through check_at with disk_check
    as validate_one does for a team without ccjin, and keeps no receipts: ccjin's receipts are read off the clone's
    disk, so they come back only from a local tier, where what runs is ccjin, never the tier's suite
    (SPEC-tatertot-stage5 §2 G9). On a local tier, check_at runs land-check with the suite
    ":", which runs nothing: land-check checks the toolchain fingerprint, stopping with a toolchain result on a
    mismatch, then checks the clone out at C and cleans it; then ccjin_validation_runs makes the ccjin runs there,
    recorded under "ccjin". ccjin's exit 1 means a check ran and failed, so a level exiting 1 makes the result "fail";
    exit 6 means a check is unproven, so that level goes to the status read below with the levels that exited 0; any
    other non-zero exit means ccjin gave no pass or fail verdict (no check failed), so it makes the result "broken",
    with a detail naming the level and its exit code, for validate_one to rerun rather than file. A status
    answer it cannot read before the runs or no checks at either level makes the result "error", and nothing is held.
    Otherwise the run's receipts file set (the clone's validation/jin/ against C's tree) is held for the next G7 receipts
    commit (hold_receipts), under the landing lock taken around the hold only. When all levels that ran exited 0 or 6,
    _ccjin_unproven reads each run level's `ccjin status` again (SPEC v5.5 §10 step 4, "A check left unproven"): a
    listed check whose verdict is not "proven" makes the result "unproven", with a detail naming the checks, for
    validate_one to rerun rather than file; an answer it cannot read, or one listing problems, makes the result
    "error" with that line. A level that exited 6 when no level's read names an unproven check makes the result "broken"
    with "ccjin run --level <level> exited 6" in the detail: ccjin contradicted itself, which is never a pass. It reads
    status, not `ccjin proven <C>`: proven reads only C's committed receipts, and this run's receipts are left
    uncommitted in the clone (a copy held for the next G7 receipts commit), so proven would call every fresh run unproven. The result is "pass", "fail", "broken",
    "unproven", "error", or check_at's own result when land-check did not pass or fail."""
    if not a.get("local"):
        return check_at(ports, team, a, C, "validation", partial(disk_check, ports))
    res = check_at(ports, team, a, C, "validation", suite=":")
    if res["result"] not in ("pass", "fail"):
        return res
    ccjin, places = ports.find_tool("ccjin")
    if ccjin is None:
        return res | {"result": "error", "detail": f"ccjin is not on {places[0]} nor in {places[1]}"}
    clone = Path(a["path"])
    before = tree_receipts(ports, clone, C)
    runs = ccjin_validation_runs(ports, team, a, C, ccjin)
    if isinstance(runs, str):
        return res | {"result": "error", "detail": runs}
    if all(code == "no checks" for code in runs.values()):
        return res | {"ccjin": runs, "result": "error",
                      "detail": "ccjin selected nothing: ccjin status lists no integration or validation check"}
    if file_set := receipts_file_set(before, receipt_files(ports, clone)):
        with Lock(ports, team):
            ports.hold_receipts(team, file_set)
    return _ccjin_verdict(ports, team, a, ccjin, runs, res)


def _ccjin_verdict(ports: LandingPorts, team: Team, a: dict, ccjin: str, runs: dict, res: dict) -> dict:
    if 1 in runs.values():
        return res | {"ccjin": runs, "result": "fail"}
    if broke := [f"ccjin run --level {level} exited {code}" for level, code in runs.items()
                 if code not in (0, 6, "no checks")]:
        return res | {"ccjin": runs, "result": "broken", "detail": "; ".join(broke)}
    unproven = _ccjin_unproven(ports, team, a, ccjin, runs)
    if isinstance(unproven, str):
        return res | {"ccjin": runs, "result": "error", "detail": unproven}
    if unproven:
        return res | {"ccjin": runs, "result": "unproven",
                      "detail": "checks unproven after ccjin run: " + ", ".join(unproven)}
    if six := [f"ccjin run --level {level} exited 6" for level, code in runs.items() if code == 6]:
        return res | {"ccjin": runs, "result": "broken",
                      "detail": "; ".join(six) + ", yet ccjin status lists no unproven check"}
    return res | {"ccjin": runs}


def _ccjin_unproven(ports: LandingPorts, team: Team, a: dict, ccjin: str, runs: dict) -> list[str] | str:
    """The ids, in ccjin's order, of the checks G9's ccjin runs left unproven (SPEC v5.5 §10 step 4, "A check left
    unproven"): for each level in runs that was run (not "no checks"), `ccjin status --level <level> --json` in tier
    a's clone with the same per-level env as ccjin_validation_runs, and every listed check whose "verdict" is not
    "proven". status, not `ccjin proven <C>`: proven reads only C's committed receipts, and G9's fresh receipts are
    still uncommitted in the clone (held for the next G7 receipts commit), so proven would call every fresh run
    unproven; status reads the code as it stands in the clone, receipts included. A str, one line naming the answer,
    when an answer is not a JSON object with a "checks" list and no "error" key, or naming its first problem when
    its "problems" list is not empty: a status with problems proves nothing."""
    ids = []
    for level in (level for level, code in runs.items() if code != "no checks"):
        words = ["status", "--level", level, "--json"]
        status = ports.receipts.capture(a["path"], words,
                                env=dict(team_env(ports, team, level), **a.get("remote_env", {})))
        try:
            answer = json.loads(status.stdout)
        except ValueError:
            answer = None
        if not (isinstance(answer, dict) and "error" not in answer and isinstance(answer.get("checks"), list)):
            return (f"ccjin {' '.join(words)} answered (exit {status.returncode}): "
                    f"{(status.text().strip() or status.error_text().strip())[:300]}")
        if problems := answer.get("problems"):
            return f"ccjin {' '.join(words)} lists a problem: {json.dumps(problems[0])[:300]}"
        ids += [check["id"] for check in answer["checks"] if check.get("verdict") != "proven"]
    return ids

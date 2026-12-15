from __future__ import annotations

import json
import shlex
from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.landing.workspace import team_env
from dan.model.errors import ProcessError
from dan.paths.landing import RECEIPT_DIRS, RECEIPT_GLOBS, WITHOUT_RECEIPTS

# Only the tracked receipt folder is restored or cleaned; .jin/ stays excluded from comparisons but is never touched.
RECEIPTS_TO_RESTORE = (RECEIPT_DIRS[0], RECEIPT_GLOBS[0])
from dan.ports.git import GitIndex
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def work_changes(ports: LandingPorts, repo: Path | str, base: str, tip: str) -> list[str]:
    """Direct changes for rebase overlap and G7, counting both sides of a move and excluding Jin output."""
    return ports.git_history.changed_paths(str(repo), base, tip, paths=WITHOUT_RECEIPTS)


def restore_receipts(git: GitIndex, folder: Path) -> None:
    """Restore the current integration commit's receipts under validation/jin/: tracked ones to their committed
    content, untracked ones removed. Never .jin/: that is Jin 1's own working state (its index, locks and logs,
    ignored by git, gigabytes on a team's integration tree), not receipts; deleting it would break a running ccjin
    and force a rebuild of its index. Ignored files are never removed."""
    repo = str(folder)
    root, glob = RECEIPTS_TO_RESTORE
    # Restore only when there are tracked changes. Git rejects a pathspec that has never been tracked.
    changed = git.status(repo, untracked="no")
    if any(p.startswith(root) for p in changed):
        git.restore(repo, [glob])
    git.clean(repo, (glob,), include_ignored=False)


def fresh_failed_receipts(
    ports: LandingPorts,
    team: Team,
    folder: Path,
    steps: list[tuple[str, str]],
    verdicts: tuple[str, ...] = ("failed", "broken", "flaky"),
    not_proven: bool = False,
) -> list[list[dict] | None]:
    """For each (name, command) of steps whose command holds `<ccjin> run <words>` (the word naming the ccjin binary
    followed by "run", as g7_test_failures finds it, less the ")" g7_commands' subshell closes with), ask
    `<ccjin> status <words> --json` in folder with the integration group's team_env; the checks selected then run
    with `<ccjin> run --fresh <their ids>` there, so the step run after it is answered by the receipts that fresh run
    made. By default a check is selected when its verdict is one of verdicts (failed, broken or flaky); a flaky check
    only where flaky does not count for it (rules 1 and 2 apply there only): `<ccjin> status <its id> --json`, asked
    for it alone, exits 7; a flaky check that exits otherwise (0: flaky counts) is not run fresh. With not_proven
    (zit --fresh, §6 step 2), every check whose verdict is not "proven" is selected, a counted flaky and a check with
    no verdict included, and verdicts is not read; when the status answer cannot be read there, no receipt is known
    proven, so every check the step names runs fresh (`<ccjin> run --fresh <words>`); a ccjin that cannot be started
    then raises (ccjin_zit finds it first). Otherwise a proven receipt answers: a check read as proven is never run
    fresh. Returns, per step, the checks of the same status asked again after the fresh run (rerun_flaky reads their
    verdicts), or None when nothing ran fresh: a step that is no ccjin step, ccjin not found (without not_proven), a
    status answer that is not a JSON object with a "checks" list (without not_proven), or no check selected."""
    return [_refresh_selected(ports, team, folder, command, verdicts, not_proven) for _, command in steps]


def _refresh_selected(
    ports: LandingPorts, team: Team, folder: Path, command: str, verdicts: tuple[str, ...], not_proven: bool
) -> list[dict] | None:
    words = status_words(command)
    checks = _checks(ports, team, folder, words) if words is not None else None
    ids = [check.get("id") for check in checks or [] if _selected(ports, team, folder, check, verdicts, not_proven)]
    if not_proven and checks is None and words is not None:
        ids = words[2:-1]  # status unreadable under zit --fresh: every check the step names runs fresh
    if not ids:
        return None
    ports.receipts.capture(folder, ["run", "--fresh", *ids], env=team_env(ports, team, "integration"))
    return _checks(ports, team, folder, words)


def _selected(
    ports: LandingPorts,
    team: Team,
    folder: Path,
    check: dict,
    verdicts: tuple[str, ...],
    not_proven: bool,
) -> bool:
    verdict = check.get("verdict")
    if not_proven:
        return verdict != "proven"
    return verdict in verdicts and (verdict != "flaky" or _flaky_does_not_count(ports, team, folder, check.get("id")))


def _flaky_does_not_count(ports: LandingPorts, team: Team, folder: Path, check_id: str) -> bool:
    """ccjin's JSON carries no flaky_ok: `ccjin status` exits 7 when a check is flaky and flaky does not count for it,
    0 when it counts. One id per call, since a failed check's exit 1 takes precedence over 7 in a call covering
    several."""
    return (
        ports.receipts.capture(
            folder, ["status", check_id, "--json"], env=team_env(ports, team, "integration")
        ).returncode
        == 7
    )


def _checks(ports: LandingPorts, team: Team, folder: Path, words: list[str]) -> list[dict] | None:
    """The "checks" of the status answer; None when ccjin cannot be started (not found) or its answer is not a JSON
    object with a "checks" list."""
    try:
        answer = ports.receipts.capture(folder, words[1:], env=team_env(ports, team, "integration"))
    except (OSError, ProcessError):
        return None
    try:
        status = json.loads(answer.stdout)
    except ValueError:
        return None
    return status["checks"] if isinstance(status, dict) and isinstance(status.get("checks"), list) else None


INTEGRATION_COMMAND = "( export GROUP=integration CODETEAM_TEST_GROUP=integration; {}\n)"


def run_selectors(command: str) -> list[str] | None:
    """Only unwrap commands generated by Dan. Preserve arbitrary shell steps intact."""
    words = status_words(command)
    if words:
        invocation = shlex.join([words[0], "run", *words[2:-1]])
        if command in (invocation, INTEGRATION_COMMAND.format(invocation)):
            return words[2:-1]
    return None


def status_words(command: str) -> list[str] | None:
    """g7_test_failures' status command for a ccjin step's command: the ccjin word followed by "run", the same words
    with "status" for "run" and "--json" added, less a closing ")"; None when there is none or shlex cannot split the
    command (a step that is not ccjin's may be any shell)."""
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    for at, word in enumerate(words[:-1]):
        if Path(word).name == "ccjin" and words[at + 1] == "run":
            rest = words[at + 2 :]
            return [word, "status", *(rest[:-1] if rest[-1:] == [")"] else rest), "--json"]
    return None


def rerun_flaky(
    ports: LandingPorts, team: Team, folder: Path, steps: list[tuple[str, str]], results: list[dict]
) -> list[dict]:
    """results (step_results' answer for steps, in order), with each failed ccjin step whose status names a flaky
    check run again: fresh_failed_receipts runs that step's flaky checks (those where flaky does not count) once more with `<ccjin> run --fresh <ids>`
    in folder, and when every check of the step is then proven, the step's result counts as passed (outcome "PASS")
    and a line saying so is printed. Any other step, or one still holding a check that is not proven, keeps its
    result, and g7_test_failures reads its failures. Nothing runs a third time: the flaky checks run once here."""
    failed = [(at, step) for at, (step, result) in enumerate(zip(steps, results)) if step_failed(result["outcome"])]
    after = fresh_failed_receipts(ports, team, folder, [step for _, step in failed], ("flaky",))
    results = list(results)
    for (at, (name, _)), checks in zip(failed, after):
        if checks and all(check.get("verdict") == "proven" for check in checks):
            results[at] = results[at] | {"outcome": "PASS"}
            ports.emit(
                f"G7: {name}: PASS: its flaky checks were proven on a fresh run (`ccjin run --fresh`)", flush=True
            )
    return results


def g7_test_failures(ports: LandingPorts, team: Team, folder: Path, step: str, command: str) -> list[dict]:
    """The failure entries of one failed G7 step, each {"step": step, "check": <ccjin check id or None>, "tests":
    [failing test names]}. A ccjin step (its command holds `<ccjin> run ...`, as ccjin_g7_steps builds it and
    g7_commands wraps it) asks `<ccjin> status ... --json` with the same words in folder, with the integration
    group's team_env, and gives one entry per check whose verdict is not "proven", its tests the check's failures'
    names in order ([] when it names none: the check then compares whole). Any other step, a ccjin step whose words
    cannot be found, a status answer that is not a JSON object with a "checks" list, or one where every check is
    proven gives one entry with check None and tests [] (the step compares whole). A run's free text is never parsed: only ccjin's JSON names tests."""
    whole = [{"step": step, "check": None, "tests": []}]
    words = status_words(command)
    if words is None:
        return whole
    checks = _checks(ports, team, folder, words)
    if checks is None:
        return whole
    entries = [
        {"step": step, "check": check["id"], "tests": [failure["name"] for failure in check.get("failures", [])]}
        for check in checks
        if check["verdict"] != "proven"
    ]
    # The step failed, so it never answers with nothing: every check proven means ccjin itself failed the run.
    return entries or whole

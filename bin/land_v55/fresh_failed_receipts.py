"""fresh_failed_receipts: run fresh the ccjin checks of ccjin steps (the G7 family's, and zit's G4 run) whose receipts
record a failure, so no such receipt answers the steps (SPEC v5.5 §8 step 3, "On a team that tests through ccjin",
rule 2)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fresh_failed_receipts(team: Team, folder: Path, steps: list[tuple[str, str]],
                          verdicts: tuple[str, ...] = ("failed", "flaky")) -> list[list[dict] | None]:
    """For each (name, command) of steps whose command holds `<ccjin> run <words>` (the word naming the ccjin binary
    followed by "run", as g7_test_failures finds it, less the ")" g7_commands' subshell closes with), ask
    `<ccjin> status <words> --json` in folder with the integration group's team_env; the checks whose verdict is
    one of verdicts (by default failed or flaky) then run with `<ccjin> run --fresh <their ids>` there, so the step
    run after it is answered by the receipts that fresh run made. A flaky check runs fresh only where flaky does not
    count for it (rules 1 and 2 apply there only): `<ccjin> status <its id> --json`, asked for it alone, exits 7; a
    flaky check that exits otherwise (0: flaky counts) is not run fresh. A proven receipt still answers: proven checks
    are never run fresh. Returns, per step, the checks of the same status asked again after the fresh run (rerun_flaky
    reads their verdicts), or None when nothing ran fresh: a step that is no ccjin step, ccjin not found, a status
    answer that is not a JSON object with a "checks" list, or no check with one of verdicts."""
    return [_fresh(team, folder, command, verdicts) for _, command in steps]


def _fresh(team: Team, folder: Path, command: str, verdicts: tuple[str, ...]) -> list[dict] | None:
    words = _status_words(command)
    checks = _checks(team, folder, words) if words is not None else None
    ids = [check.get("id") for check in checks or [] if check.get("verdict") in verdicts
           and (check.get("verdict") != "flaky" or _flaky_does_not_count(team, folder, words[0], check.get("id")))]
    if not ids:
        return None
    host.subprocess.run([words[0], "run", "--fresh", *ids], cwd=folder, env=host.team_env(team, "integration"),
                        capture_output=True, text=True)
    return _checks(team, folder, words)


def _flaky_does_not_count(team: Team, folder: Path, ccjin: str, check_id: str) -> bool:
    """ccjin's JSON carries no flaky_ok: `ccjin status` exits 7 when a check is flaky and flaky does not count for it,
    0 when it counts. One id per call, since a failed check's exit 1 takes precedence over 7 in a call covering
    several."""
    return host.subprocess.run([ccjin, "status", check_id, "--json"], cwd=folder,
                               env=host.team_env(team, "integration"), capture_output=True, text=True).returncode == 7


def _checks(team: Team, folder: Path, words: list[str]) -> list[dict] | None:
    """The "checks" of the status answer; None when ccjin cannot be started (not found) or its answer is not a JSON
    object with a "checks" list."""
    try:
        answer = host.subprocess.run(words, cwd=folder, env=host.team_env(team, "integration"),
                                     capture_output=True, text=True)
    except OSError:
        return None
    try:
        status = host.json.loads(answer.stdout)
    except ValueError:
        return None
    return status["checks"] if isinstance(status, dict) and isinstance(status.get("checks"), list) else None


def _status_words(command: str) -> list[str] | None:
    """g7_test_failures' status command for a ccjin step's command: the ccjin word followed by "run", the same words
    with "status" for "run" and "--json" added, less a closing ")"; None when there is none or shlex cannot split the
    command (a step that is not ccjin's may be any shell)."""
    try:
        words = host.shlex.split(command)
    except ValueError:
        return None
    for at, word in enumerate(words[:-1]):
        if host.Path(word).name == "ccjin" and words[at + 1] == "run":
            rest = words[at + 2:]
            return [word, "status", *(rest[:-1] if rest[-1:] == [")"] else rest), "--json"]
    return None

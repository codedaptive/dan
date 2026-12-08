"""g7_test_failures: what one failed G7 step failed, by ccjin check and test, so a G7 failure can be compared by test
with the base's run (SPEC v5.5 §11 "Where these runs happen")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_test_failures(team: Team, folder: Path, step: str, command: str) -> list[dict]:
    """The failure entries of one failed G7 step, each {"step": step, "check": <ccjin check id or None>, "tests":
    [failing test names]}. A ccjin step (its command holds `<ccjin> run ...`, as ccjin_g7_steps builds it and
    g7_commands wraps it) asks `<ccjin> status ... --json` with the same words in folder, with the integration
    group's team_env, and gives one entry per check whose verdict is not "proven", its tests the check's failures'
    names in order ([] when it names none: the check then compares whole). Any other step, a ccjin step whose words
    cannot be found, a status answer that is not a JSON object with a "checks" list, or one where every check is
    proven gives one entry with check None and tests [] (the step compares whole). A run's free text is never parsed: only ccjin's JSON names tests."""
    whole = [{"step": step, "check": None, "tests": []}]
    words = _status_words(command)
    if words is None:
        return whole
    answer = host.subprocess.run(words, cwd=folder, env=host.team_env(team, "integration"),
                                 capture_output=True, text=True)
    try:
        status = host.json.loads(answer.stdout)
    except ValueError:
        return whole
    if not (isinstance(status, dict) and isinstance(status.get("checks"), list)):
        return whole
    entries = [{"step": step, "check": check["id"], "tests": [failure["name"] for failure in check.get("failures", [])]}
               for check in status["checks"] if check["verdict"] != "proven"]
    # The step failed, so it never answers with nothing: every check proven means ccjin itself failed the run.
    return entries or whole


def _status_words(command: str) -> list[str] | None:
    """The status command for a ccjin step's command: from the word naming the ccjin binary that is followed by
    "run", the same words with "status" for "run" and "--json" added, less the ")" g7_commands' subshell closes
    with; None when the command holds no such words or shlex cannot split it (a step that is not ccjin's may be
    any shell)."""
    try:
        words = host.shlex.split(command)
    except ValueError:
        return None
    for at, word in enumerate(words[:-1]):
        if host.Path(word).name == "ccjin" and words[at + 1] == "run":
            rest = words[at + 2:]
            return [word, "status", *(rest[:-1] if rest[-1:] == [")"] else rest), "--json"]
    return None

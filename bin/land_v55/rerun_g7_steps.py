"""rerun_g7_steps: run again the G7 steps that hold some failure entries, in any folder (the base run and the one-out
runs of SPEC v5.5 §11 "Where these runs happen")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerun_g7_steps(team: Team, folder: Path, rec: dict, entries: list[dict]) -> list[dict]:
    """Run in folder, one after another (step_results with concurrent=False, the integration group's team_env), each
    distinct step among entries, in the entries' order: a ccjin step (its command in rec["g7"] holds `<ccjin> run`) as
    `<ccjin> run --level integration <the entries' check ids>`, or as recorded when an entry of that step has check
    None (the whole step failed); any other step as recorded in rec["g7"]. Before they run, fresh_failed_receipts
    runs fresh the ccjin checks whose receipts record failed, broken, or flaky where it does not count, so no such
    receipt answers them (none runs fresh where `ccjin status` cannot be read); after, rerun_flaky runs once more,
    fresh, the flaky checks of each failed ccjin step, which then passes when they are all proven (SPEC v5.5 §8 step 3, ccjin rules 1 and 2). One line per step names its
    outcome. Returns the failure entries those runs give: for each failed step, g7_test_failures on the command
    run."""
    recorded = {step["step"]: step["command"] for step in rec["g7"]}
    steps = [(name, _command(recorded[name], [entry["check"] for entry in entries if entry["step"] == name]))
             for name in dict.fromkeys(entry["step"] for entry in entries)]
    host.fresh_failed_receipts(team, folder, steps)
    results = host.rerun_flaky(team, folder, steps,
                               host.step_results(folder, steps, host.team_env(team, "integration"), concurrent=False))
    for (name, _), result in zip(steps, results):
        print(f"G7 rerun in {folder}: {name}: {result['outcome']}")
    return [entry for (name, command), result in zip(steps, results) if host.step_failed(result["outcome"])
            for entry in host.g7_test_failures(team, folder, name, command)]


def _command(recorded: str, checks: list[str | None]) -> str:
    """A ccjin step narrowed to the checks, or the recorded command when it is no ccjin step or a check is None."""
    ccjin = _ccjin(recorded)
    if ccjin is None or None in checks:
        return recorded
    return " ".join(host.shlex.quote(word) for word in (ccjin, "run", "--level", "integration", *dict.fromkeys(checks)))


def _ccjin(command: str) -> str | None:
    """The word naming the ccjin binary that is followed by "run", as g7_test_failures finds it; None without one
    (a step that is not ccjin's may be any shell, which shlex may not split)."""
    try:
        words = host.shlex.split(command)
    except ValueError:
        return None
    return next((word for word, after in zip(words, words[1:]) if host.Path(word).name == "ccjin" and after == "run"),
                None)

"""base_run: which of a landing's G7 failures pass on the base it would publish onto (SPEC v5.5 §11 "What a publish
runs", "Where these runs happen")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def base_run(team: Team, rec: dict, folder: Path, cfg: Path) -> tuple[list[dict], bool]:
    """The entries of rec["g7_failures"] that do not fail on rec["base"], and whether the landing was backed out.
    On a team that runs ccjin, `ccjin proven <base> --json` answers first (_proven): an entry whose check is proven
    there passes there; one whose check is failed there fails there when the base's failures name each of its tests
    (failing_entries), or, with no tests, whatever they name. An entry with check None, a check the answer lacks or
    gives any other verdict (for example unproven, broken, flaky), or none at all, a failed base check with no
    failures named against an entry naming tests, or an answer that cannot be read, is unanswered. Every entry
    answered: nothing is backed out or run. Otherwise
    reset_landing backs the landing out to the base (rec's "g7_placeless" owed in OWED_FILE, integration and its
    folder on it, LANDING_FILE removed),
    rerun_g7_steps runs the unanswered entries there, and each fails on the base when it fails in that run (failing_entries)."""
    entries = rec["g7_failures"]
    proven = _proven(team, rec["base"], folder) if host.runs_ccjin(team) else {}
    answers = [_answer(entry, proven) for entry in entries]
    asked = [entry for entry, answer in zip(entries, answers) if answer is None]
    print(f"base run: {len(entries) - len(asked)} of {len(entries)} G7 failures answered from ccjin's receipts for "
          f"{rec['base']}")
    if not asked:
        return [entry for entry, fails in zip(entries, answers) if not fails], False
    host.reset_landing(team, rec, folder, cfg)
    again = host.failing_entries(asked, host.rerun_g7_steps(team, folder, rec, asked))
    return [entry for entry, fails in zip(entries, answers)
            if not (fails or (fails is None and entry in again))], True


def _proven(team: Team, commit: str, folder: Path) -> dict[str, dict]:
    """The checks of `ccjin proven <commit> --json` by id, failures included (ccjin_proven keeps no failures); {} when
    ccjin is not found or its answer is not a JSON object with a checks list."""
    ccjin = host.find_tool("ccjin")[0]
    if ccjin is None:
        return {}
    run = host.subprocess.run([ccjin, "proven", commit, "--json"], cwd=folder, env=host.team_env(team, "integration"),
                              capture_output=True, text=True)
    try:
        answer = host.json.loads(run.stdout)
    except ValueError:
        return {}
    if not isinstance(answer, dict) or not isinstance(answer.get("checks"), list):
        return {}
    return {check.get("id"): check for check in answer["checks"]}


def _answer(entry: dict, proven: dict[str, dict]) -> bool | None:
    """Whether the entry fails on the base by its receipts: False on a proven check, by its tests on a failed one,
    None on any other verdict or when the receipts do not say."""
    check = proven.get(entry["check"]) if entry["check"] is not None else None
    verdict = check.get("verdict") if check is not None else None
    if verdict == "proven":
        return False
    if verdict != "failed":
        return None
    tests = [failure["name"] for failure in check.get("failures", [])]
    if entry["tests"] and not tests:
        return None
    return bool(host.failing_entries([entry], [{"step": entry["step"], "check": entry["check"], "tests": tests}]))

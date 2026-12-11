"""base_run: which of a landing's G7 failures pass on the base it would publish onto (SPEC v5.5 §11 "What a publish
runs", "Where these runs happen")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def base_run(team: Team, rec: dict, folder: Path) -> tuple[list[dict], bool]:
    """The entries of rec["g7_failures"] that do not fail on rec["base"], and whether the landing was backed out.
    On a team that runs ccjin, ccjin's receipts for the base answer first (ccjin_proven: `ccjin proven <base>
    --json`): an entry whose check is proven there passes there. A receipt that records a failure answers nothing
    (SPEC v5.5 §8 step 3, ccjin rule 2), so an entry whose check is failed there, gives any other verdict (for
    example unproven, broken, flaky) or none at all, an entry with check None, and every entry when the answer
    cannot be read, is unanswered. Every entry answered: nothing is backed out or run. Otherwise reset_landing backs
    the landing out to the base (rec's "g7_placeless" owed in OWED_FILE, integration and its folder on it,
    LANDING_FILE removed), rerun_g7_steps runs the unanswered entries there (their failed, broken and uncounted
    flaky checks fresh), and each fails on the base when it fails in that run (failing_entries)."""
    entries = rec["g7_failures"]
    verdicts = ({check["check"]: check["verdict"] for check in host.ccjin_proven(team, rec["base"], folder).get(
        "checks", [])} if host.runs_ccjin(team) else {})
    asked = [entry for entry in entries if verdicts.get(entry["check"]) != "proven"]
    print(f"base run: {len(entries) - len(asked)} of {len(entries)} G7 failures answered from ccjin's receipts for "
          f"{rec['base']}")
    if not asked:
        return entries, False
    host.reset_landing(team, rec, folder)
    again = host.failing_entries(asked, host.rerun_g7_steps(team, folder, rec, asked))
    return [entry for entry in entries if entry not in again], True

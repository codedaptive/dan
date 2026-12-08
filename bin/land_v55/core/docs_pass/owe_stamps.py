# owe_stamps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def owe_stamps(team: Team, pend: list[dict], take: list[dict]) -> None:
    """A late row (a stated level with no pending row) joins land/docs-pending.jsonl before the stamp is tried: after
    this promotion it is below base, and collect_stamps never looks there again (moot #3882, 2026-11-11: the stamp
    for 0b6b43755e failed and packages-cognition-deps's level was lost). This is the v5.4 promotion path; v5.5 stamps
    in the landing (stamp_in_landing, history "ccwuji") or at G8 (stamp_after_publish, history jj)."""
    late = [row for row in take if row not in pend]
    if late:
        pend.extend(late)
        (team.dir / "docs-pending.jsonl").write_text("".join(json.dumps(row) + "\n" for row in pend))

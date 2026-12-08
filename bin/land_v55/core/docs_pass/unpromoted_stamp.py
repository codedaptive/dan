# unpromoted_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unpromoted_stamp(team: Team, h: str, wo: str) -> str | None:
    """An earlier stamp not on base yet: open (cut, in Stage 2 or 4, or sent back), or landed with its tip outside h.
    While there is one, a promotion cuts no stamp, and what it owes stays in docs-pending.jsonl for the first
    promotion that holds that stamp, which then builds on it (Orc-Moot #4267, 2026-11-14: each stamp was cut from
    integration while the one before sat only on landing, so two stamps changed the same version line, and four in one
    morning were sent back at Stage 4, each waiting for a promote, a wo-pull and a hand merge). Landing is one line,
    so the newest landed stamp inside h means every older one is too. This is the v5.4 promotion path; v5.5 stamps
    in the landing (stamp_in_landing, history "ccwuji") or at G8 (stamp_after_publish, history jj)."""
    d = team.dir / "wo"
    for f in sorted(d.glob("docs-stamp-*.json")):
        other = f.name[:-len(".json")]
        if other != wo and "." not in other and not (d / f"{other}.landed.json").exists() \
                and not (d / f"{other}.retired.json").exists():
            return other
    is_anc = ancestry(team)
    for other, tip in landed_stamps(team):
        if other == wo:
            continue
        return None if is_anc(tip, h) else other
    return None

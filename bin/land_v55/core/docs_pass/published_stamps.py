# published_stamps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def published_stamps(team: Team, base: str, h: str) -> list[str]:
    """Tips of the landed stamps that this promotion carries to base (in h, not in base), the newest first."""
    is_anc = ancestry(team)
    tips = []
    for _, tip in landed_stamps(team):
        if is_anc(tip, base):
            break
        if is_anc(tip, h):
            tips.append(tip)
    return tips

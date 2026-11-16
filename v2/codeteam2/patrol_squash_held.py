"""The patrol's SQUASH HELD check for a [land] v55 team: the v5.5 gate, then squash_held on the team's land/ and
<repo>/.jj (D5539), under the patrol's rule that one check never fails the patrol (D5540).
"""
from pathlib import Path

from .squash_held import squash_held


def patrol_squash_held(t, now: float) -> list[str]:
    """squash_held's lines for a [land] v55 team; [] for any other team, or when the check fails."""
    from .team import v1
    try:
        if v1.land_v55(t):
            return squash_held(t.root / "land", Path(t.repo) / ".jj", now)
    except Exception:      # a patrol never fails on one check
        pass
    return []

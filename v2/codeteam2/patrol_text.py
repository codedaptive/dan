"""The patrol's ride-along instructions for the team's branch flow. A [land] v55 team's hourly copies go to
refs/backup/* on GitHub and nothing to refs/heads (S-23), so its BRANCHES line says live work is copied there
rather than pushed."""
from . import patrol

_V55_TEXT = patrol.TEXT.replace(
    "(here and on GitHub), live work's get pushed. Lines: ",
    "(here and on GitHub); live work's are copied hourly to refs/backup/* on GitHub, never pushed to its "
    "branches. Lines: ")


def patrol_text(t) -> str:
    """patrol.TEXT itself for v5.4; the refs/backup wording under [land] v55."""
    from .team import v1
    return _V55_TEXT if v1.land_v55(t) else patrol.TEXT

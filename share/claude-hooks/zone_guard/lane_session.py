from zone_guard.config import LANE, SWT


def lane_session():
    """Any codeteam lane, a whole-repo one too (aimodel's data, training, testing):
    the compaction and note hooks apply."""
    return bool(SWT) and bool(LANE)

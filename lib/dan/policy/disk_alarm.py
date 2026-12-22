from pathlib import Path

from dan.policy.disk_warning import disk_warning

DISK_ALARM_GB = 100


def disk_alarm(free_gib: float, state: dict, now: float, root: Path) -> tuple[dict, str | None]:
    """(the new state, the alarm line or None). state: {"under", "above_since"} from the last check. The alarm re-arms
    by disk_warning's rule: only once free space has stayed at or over DISK_ALARM_GB for its re-arm time."""
    gb = free_gib * 2**30 / 1e9
    above_since = state.get("above_since")
    if gb < DISK_ALARM_GB:
        above_since = None
    elif above_since is None:
        above_since = now
    above_s = 0.0 if above_since is None else now - above_since
    warned, text = disk_warning(gb, DISK_ALARM_GB if state.get("under") else None, levels=(DISK_ALARM_GB,),
                                rearm=DISK_ALARM_GB, above_s=above_s)
    new = {"under": warned is not None, "above_since": above_since}
    if not text:
        return new, None
    return new, f"DISK LOW: {gb:.0f} GB free for {root}, under {DISK_ALARM_GB} GB"

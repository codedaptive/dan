"""disk_warning: whether falling free space is worth a line in the loop's log now."""

# Free space on the machine's data volume, every team's builds and shells on it (moot #3885, 2026-11-11: it filled
# twice, 11-09 and 11-11, and stopped every lane at once). Each level is logged once on the way down; once free space
# has stayed at or above DISK_REARM_GIB for DISK_REARM_S, the levels re-arm. 50 is the deck's red line. Time
# Machine's hourly local snapshot (taken at :00, released when its backup ends, :23 to :39 on 11-11/12) holds every file
# deleted while it lives, so free space falls through each window and comes back when it goes (moot #3923, D336). The
# 2 h outlasts a window, so that swing is one episode and one log line, not a line each hour.
DISK_WARN_GIB = (50, 20)
DISK_REARM_GIB = 80
DISK_REARM_S = 2 * 3600


def disk_warning(free, warned, levels=DISK_WARN_GIB, rearm=DISK_REARM_GIB, *, above_s=0.0, rearm_s=DISK_REARM_S):
    """(the lowest level logged so far, or None; the line to log now, or None). warned: that level from the last
    check. above_s: how long free space has stayed at or above rearm; warned is cleared only once that reaches
    rearm_s."""
    if free >= rearm:
        return (None if above_s >= rearm_s else warned), None
    crossed = [level for level in levels if free < level]
    if not crossed or (warned is not None and min(crossed) >= warned):
        return warned, None
    low = min(crossed)
    return low, f"disk: {free:.0f} GiB free, below {low} GiB"

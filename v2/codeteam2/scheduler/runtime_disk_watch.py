"""Runtime.disk_watch: a low disk written to the loop's log. Free space comes from share's disk_free_gib."""
import sys
from pathlib import Path

from dan.policy import disk_warning as patrol_mod

if (share := str(Path(__file__).resolve().parents[3] / "share")) not in sys.path:
    sys.path.insert(0, share)
from codeteam_disk_free import disk_free_gib  # noqa: E402


def disk_watch(self, st, now):
    """Every disk_check_s (60 s), whatever patrol_min says: a disk can fill in minutes. A low disk is logged once per
    level until free space has stayed at or above the re-arm level for 2 h (patrol.disk_warning; "above_since" is when
    it last rose there). An unreadable free space is logged and skipped until the next check. 0 turns it off."""
    every_s = getattr(self.team, "disk_check_s", 60)
    if not every_s:
        return
    meta = st.setdefault("_disk", {})
    if now - (meta.get("at") or 0) < every_s:
        return
    meta["at"] = now
    free = disk_free_gib(self.team.t.root)
    if free is None:
        self.log("disk check skipped: free space unreadable")
        return
    meta["free_gib"] = round(free, 1)
    if free >= patrol_mod.DISK_REARM_GIB:
        meta.setdefault("above_since", now)
    else:
        meta.pop("above_since", None)
    meta["warned"], text = patrol_mod.disk_warning(free, meta.get("warned"),
                                                   above_s=now - meta.get("above_since", now))
    if text:
        self.log(text)

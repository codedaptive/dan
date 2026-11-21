"""Runtime.disk_watch: a low disk told to the orchestrator and Bob."""
from .. import patrol as patrol_mod


def disk_watch(self, st, now):
    """Every disk_check_s (60 s), whatever patrol_min says: a disk can fill in minutes. A low disk wakes the
    orchestrator and tells Bob through herdr, once per level until free space has stayed above the re-arm level for
    2 h (patrol.disk_warning; "above_since" is when it last rose there). 0 turns it off."""
    every_s = getattr(self.team, "disk_check_s", 60)
    if not every_s:
        return
    meta = st.setdefault("_disk", {})
    if now - (meta.get("at") or 0) < every_s:
        return
    meta["at"] = now
    try:
        free = patrol_mod.free_gib(self.team.t.root)
    except OSError as e:
        self.log(f"disk check skipped: {e}")
        return
    meta["free_gib"] = round(free, 1)
    if free >= patrol_mod.DISK_REARM_GIB:
        meta.setdefault("above_since", now)
    else:
        meta.pop("above_since", None)
    meta["warned"], text = patrol_mod.disk_warning(free, meta.get("warned"), self.team.t.manifest,
                                                   above_s=now - meta.get("above_since", now))
    if text:
        self.store.add("general", "codeteam", "REQUEST", self.team.t.orc_name(), "orc", text)
        self.herdr.notify(f"codeteam {self.team.product}: disk low", text[:300])
        self.log(f"disk: {free:.0f} GiB free; the orchestrator is told")

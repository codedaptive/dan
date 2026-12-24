"""Runtime.disk_watch: low disk alarms and per-level warnings."""
from types import SimpleNamespace

from dan.model.errors import ProcessError
from dan.paths.new_stored_names import NEW_STORED
from dan.policy import disk_warning as patrol_mod
from dan.policy.disk_alarm import disk_alarm


def disk_watch(self, st: dict, now: float) -> None:
    """Check every disk_check_s independently of patrol. Zero disables the check."""
    every_s = getattr(self.team, "disk_check_s", 60)
    if not every_s:
        return
    meta = st.setdefault("_disk", {})
    if now - (meta.get("at") or 0) < every_s:
        return
    meta["at"] = now
    try:
        free = self.ports.disk_free_gib(self.team.data.root)
    except ProcessError:
        free = None
    if free is None:
        self.log("disk check skipped: free space unreadable")
        return
    meta["free_gib"] = round(free, 1)
    meta["alarm"], text = disk_alarm(free, meta.get("alarm") or {}, now, self.team.data.root)
    if text:
        self.log(text)
        self.herdr.notify(f"codeteam {self.team.product}: disk low", text)
        if self.creator_sender is not None:
            self.creator_sender(self.team, SimpleNamespace(sender=NEW_STORED.sender), "NOTE", "creator", text)
    if free >= patrol_mod.DISK_REARM_GIB:
        meta.setdefault("above_since", now)
    else:
        meta.pop("above_since", None)
    meta["warned"], text = patrol_mod.disk_warning(free, meta.get("warned"),
                                                   above_s=now - meta.get("above_since", now))
    if text:
        self.log(text)

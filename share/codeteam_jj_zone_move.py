"""ZoneMove: what moving one zone onto the published origin did, for codeteam_jj.ZoneMove."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.dataclass(frozen=True)
class ZoneMove:
    status: str  # "moved", "later" (ZIT lock held), "requests" (a request folder sits on the work), "conflicted"
    # (mr: the zone left in place) or "failed"
    conflicts: dict  # commit ID -> paths still conflicted after the union step (mr: mr's replay), oldest commit first
    squash: str | None  # None, "unchanged", "changed", "conflicted" or "pending"
    squash_commit: str | None
    error: str | None

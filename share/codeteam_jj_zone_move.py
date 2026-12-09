"""ZoneMove: what moving one zone onto the published origin did, for codeteam_jj.ZoneMove."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.dataclass(frozen=True)
class ZoneMove:
    status: str  # "moved", "later" (ZIT lock or ccwuji join lock held), "conflicted" (the move refused, the zone left
    # in place), "refused" (ccwuji refused the after-publish, exit 3; the zone was not moved; error carries ccwuji's
    # text) or "failed"
    conflicts: dict  # commit ID -> the files to resolve, oldest commit first. jj: for "conflicted", each of the zone's
    # own commits already conflicted or bringing in a .jjconflict-* path, with those paths; for "moved",
    # each commit still conflicted after the move and the union step, with its paths (empty when it settled clean).
    # ccwuji: the commit whose replay conflicts and its files ("conflicted"), or the old squash commit and its files
    # ("moved" with squash "conflicted"); "failed" when ccwuji stopped the zone's folder keeps either. Empty otherwise
    squash: str | None  # None, "unchanged", "changed", "conflicted" or "pending"
    squash_commit: str | None
    error: str | None

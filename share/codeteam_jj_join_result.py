"""JoinResult: what join did, the conflicts it found and any sync warning, for codeteam_jj.JoinResult."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.dataclass(frozen=True)
class JoinResult:
    status: str  # "joined", "moved" or "conflicted"
    conflicts: dict  # conflicted commit ID -> its conflicted paths
    warning: str | None = None  # set when the join stands but the zone-folder sync after it failed: the error's text

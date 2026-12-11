"""MergeCheck: whether a trial merge was clean and its conflicted paths, for codeteam_jj.MergeCheck."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.dataclass(frozen=True)
class MergeCheck:
    clean: bool
    paths: tuple

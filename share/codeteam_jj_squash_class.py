"""Squash: a zone's squash commit, its change and commit IDs and whether it conflicts, for codeteam_jj.Squash
(named squash_class because the file system folds case and codeteam_jj_squash.py holds the squash function)."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.dataclass(frozen=True)
class Squash:
    change_id: str
    commit_id: str
    conflicted: bool

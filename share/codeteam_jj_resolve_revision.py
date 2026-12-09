"""resolve_revision: a revision's full change ID and current commit ID, for codeteam_jj.resolve_revision."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def resolve_revision(cwd, revision, *, config=None, run=None) -> tuple[str, str]:
    """Return the revision's full change ID and current commit ID, from git and ccwuji's squash refs
    (_ccwuji_commit): the change is the commit's Wuji-Change-Id, or the commit ID when it carries none; JjError when
    no squash, several squashes or no commit match."""
    if not revision:
        raise ValueError("a revision is required")
    return host._ccwuji_commit(cwd, revision, config, run)

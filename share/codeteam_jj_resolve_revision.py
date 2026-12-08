"""resolve_revision: a revision's full change ID and current commit ID, for codeteam_jj.resolve_revision."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def resolve_revision(cwd, revision, *, config, run=None) -> tuple[str, str]:
    """Return the revision's full change ID and current commit ID; JjError for a revision naming no change or several.

    Under history "ccwuji" git and ccwuji's squash refs answer it (_ccwuji_commit): the change is the commit's
    Wuji-Change-Id, or the commit ID when it carries none; JjError when no squash, several squashes or no commit
    match."""
    if not revision:
        raise ValueError("a revision is required")
    if host.history() == "ccwuji":
        return host._ccwuji_commit(cwd, revision, config, run)
    host.require_version(cwd, config=config, run=run)
    output = host._log(cwd, revision, 'change_id ++ " " ++ commit_id ++ "\\n"', config, run)
    lines = output.splitlines()
    fields = lines[0].split() if len(lines) == 1 else []
    if len(fields) != 2:
        raise host.JjError(f"cannot resolve {revision} to one change: {output.strip()!r}")
    return fields[0], fields[1]

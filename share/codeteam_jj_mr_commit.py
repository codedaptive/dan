"""_mr_commit: the change and commit a revision names in a git repository kept by mr, for codeteam_jj._mr_commit."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# git's own trailer reader, the field mr writes on every squash.
_CHANGE_TRAILER = "%(trailers:key=Mortar-Change-Id,valueonly,separator=)"


def _squash_by_change(cwd, prefix, config, run):
    # The one squash at refs/mortar/squash/* whose Mortar-Change-Id starts with prefix, as (change, commit).
    refs = host._git(["for-each-ref", f"--format=%(objectname) {_CHANGE_TRAILER}", "refs/mortar/squash/"],
                     cwd, config, run).stdout
    found = set()
    for line in refs.splitlines():
        commit, _, change = line.partition(" ")
        if change.strip().startswith(prefix):
            found.add((change.strip(), commit))
    if len(found) != 1:
        raise host.JjError(f"change {prefix} names {len(found)} squashes at refs/mortar/squash/, not one")
    return found.pop()


def _mr_commit(cwd, revision, config, run) -> tuple[str, str]:
    """Return (change, commit) for revision: a Mortar change ID or a unique prefix of one names its squash at
    refs/mortar/squash/*; anything else is a git revision. A trailing "-" is jj's parent, so `@-` is HEAD and
    `<rev>-` is `<rev>^`. change is the commit's Mortar-Change-Id, or the commit ID when it carries none. JjError
    when no squash, more than one, or no commit matches, and for a bare `@`, before any git call."""
    base = revision.rstrip("-") or revision
    parents = len(revision) - len(base)
    if revision == "@":
        # git would read @ as HEAD, but jj's @ is the working copy, which git keeps uncommitted.
        raise host.JjError(f"revision {revision}: jj's @ (the working copy) has no commit under mr; @- is HEAD")
    if host._CHANGE_ID.fullmatch(base):
        found = _squash_by_change(cwd, base, config, run)
        if not parents:
            return found
        base = found[1]
    elif base == "@":
        # jj's @ is the working copy, which git keeps uncommitted: its parent is git's HEAD.
        base, parents = "HEAD", parents - 1
    commit = host._git(["rev-parse", "--verify", f"{base}{'^' * parents}^{{commit}}"], cwd, config, run).stdout.strip()
    change = host._git(["log", "-1", f"--format={_CHANGE_TRAILER}", commit], cwd, config, run).stdout.strip()
    return change or commit, commit

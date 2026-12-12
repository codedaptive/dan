"""Resolve git revisions and Wuji changes at refs/wuji/squash/* and refs/wuji/request-squash/*/*."""

host: object

_CHANGE_TRAILER = "%(trailers:key=Wuji-Change-Id,valueonly,separator=)"


def _squash_by_change(cwd, prefix, run) -> tuple[str, str, str]:
    """Return (zone, change, commit) for the unique Wuji-Change-Id prefix match at
    refs/wuji/squash/* or refs/wuji/request-squash/*/*; otherwise raise JjError."""
    refs = host._git(["for-each-ref", f"--format=%(refname) %(objectname) {_CHANGE_TRAILER}",
                      "refs/wuji/squash/", "refs/wuji/request-squash/"], cwd, run=run).stdout
    found = set()
    for line in refs.splitlines():
        ref, commit, change = line.split(" ", 2)
        if change.strip().startswith(prefix):
            zone = ref.split("/", 4)[3]
            found.add((zone, change.strip(), commit))
    if len(found) != 1:
        raise host.JjError(f"change {prefix} names {len(found)} squashes at refs/wuji/squash/, not one")
    return found.pop()


def _ccwuji_commit(cwd, revision, run) -> tuple[str, str]:
    """Return (change, commit) for a Wuji change prefix at refs/wuji/squash/* or
    refs/wuji/request-squash/*/*, or a git revision. Each trailing '-' selects a parent;
    @- is HEAD. A commit without a Wuji-Change-Id uses its own ID as the change."""
    base = revision.rstrip("-") or revision
    parents = len(revision) - len(base)
    if revision == "@":
        raise host.JjError(f"revision {revision}: @ (the working copy) has no commit; @- is HEAD")
    if host._CHANGE_ID.fullmatch(base):
        _, change, commit = _squash_by_change(cwd, base, run=run)
        if not parents:
            return change, commit
        base = commit
    elif base == "@":
        base, parents = "HEAD", parents - 1
    commit = host._git(["rev-parse", "--verify", f"{base}{'^' * parents}^{{commit}}"], cwd, run=run).stdout.strip()
    change = host._git(["log", "-1", f"--format={_CHANGE_TRAILER}", commit], cwd, run=run).stdout.strip()
    return change or commit, commit

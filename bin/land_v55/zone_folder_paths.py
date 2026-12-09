from __future__ import annotations

from pathlib import PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_folder_paths(team: Team, zone: str, own: list[str] | None = None, at: str | None = None) -> list[str]:
    """A zone folder's sparse paths: for orc with no own, or with "." among own (a whole-tree record), the whole tree
    ("."); otherwise own (or the zone's paths when own is empty), for a non-orc zone given own also the zone's owned
    test paths (_owned_tests), its deps' (orc, no lane, has none) and the root files, with globs expanded, and for a
    non-orc zone given own on a team that runs ccjin, the lane's jin.toml (lane_jin_toml: <lane path>/jin.toml; none
    for a lane at the root), only when the commit's tree tracks it; then every conftest.py the tree tracks on the way
    from the root down to each path's parent folder, then, under jj, the files outside them that their tests load
    (loaded_test_files), duplicates dropped. The files come from the tree of one commit, read in team.repo with
    codeteam_jj.file_list, so a file the zone's commit has and the main checkout lacks is found. Under jj the commit
    is `at`, a jj revision (None: git branch zone/<zone>), resolved once to a commit id, which the test sources are
    read at too. Under history "ccwuji" it is `at` as a git revision (None: zone/<zone>'s tip) and no test loads are
    added: ccwuji folders are not jj workspaces. A glob gives its matches among the tree's files and their parent
    folders, sorted; a literal path is not checked."""
    if zone == "orc" and (not own or "." in own):
        return ["."]
    patterns = [*(own or team.zones[zone]), *_owned_tests(team, zone, own),
                *(p for dep in host.lane_deps(team, zone) for p in team.zones.get(dep, [])), *team.c("root_files", [])]
    ccwuji = host.codeteam_jj.history() == "ccwuji"
    commit = at if ccwuji and at is not None else _commit_at(team, zone, at)
    files = host.codeteam_jj.file_list(team.repo, commit, config=host.jj_config(team))
    tree = _Tree(files)
    if zone != "orc" and own:
        # Only a lane jin.toml the tree tracks is added: ccwuji's need refuses a path the repository lacks.
        patterns += [p for p in host.lane_jin_toml(host.lane_rec(team, zone).get("path"), host.runs_ccjin(team))
                     if p in tree.files]
    # A pattern that matches nothing is dropped: jj's sparse set takes paths, not patterns.
    paths = [match for p in patterns for match in (_glob(p, tree) if any(ch in p for ch in "*?[") else [p])]
    if not paths:
        host.die(f"zone {zone} has no paths for its folder: its owns, deps and root_files match nothing")
    # A test folder's conftest.py sets up its imports (tests/unit/conftest.py puts the folder's own share/ first on
    # sys.path); without it a test in the folder imports the design checkout's copy instead.
    conftests = [str(d / "conftest.py") for p in paths for d in reversed(PurePosixPath(p).parents)
                 if str(d / "conftest.py") in tree.files]
    loaded = [] if ccwuji else host.loaded_test_files(team, commit, paths, files)
    return list(dict.fromkeys([*paths, *conftests, *loaded]))


def _owned_tests(team: Team, zone: str, own: list[str] | None) -> list[str]:
    """The zone's owns entries with a "tests" path part, when a non-orc zone's folder is cut to its own paths: a
    narrow request folder still holds the tests its zone owns. With no own the zone's owns are all taken already."""
    if zone == "orc" or not own:
        return []
    return [p for p in team.zones.get(zone, []) if "tests" in PurePosixPath(p).parts]


def _commit_at(team: Team, zone: str, at: str | None) -> str:
    """The commit id of revision `at`, read with --ignore-working-copy so no folder is snapshotted. None reads
    zone/<zone>'s commit id from git: jj --ignore-working-copy does not import a git branch made since jj's last
    command, so the bookmark name may not resolve while its commit id does."""
    if at is not None:
        return host.codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", at, "-T", "commit_id"],
                                    team.repo, host.jj_config(team), None).stdout.strip()
    ref = host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/zone/{zone}^{{commit}}", check=False)
    if ref.returncode:
        host.die(f"zone {zone} has no branch zone/{zone} to read its folder paths from")
    return ref.stdout.strip()


class _Tree:
    """A commit's file list, read once for all of a folder's globs and conftest checks: the files as a set, and the
    files with their parent folders, each once, grouped by their number of `/`, since a glob part matches one
    path part and so only paths of its own depth can match."""

    def __init__(self, files: list[str]) -> None:
        self.files = set(files)
        self.by_depth: dict[int, list[str]] = {}
        for path in dict.fromkeys([*files, *(str(d) for f in files for d in PurePosixPath(f).parents if d.name)]):
            self.by_depth.setdefault(path.count("/"), []).append(path)


def _glob(pattern: str, tree: _Tree) -> list[str]:
    """The pattern's matches, sorted, as glob.glob gives them on disk: among the listed files and their parent
    folders."""
    return sorted(host.owned_glob_matches([pattern], tree.by_depth.get(pattern.count("/"), [])))

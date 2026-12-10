from __future__ import annotations

import sys
from pathlib import PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_folder_paths(team: Team, zone: str, own: list[str] | None = None, at: str | None = None,
                      checks_folder: Path | None = None) -> list[str]:
    """A zone folder's sparse paths: for orc with no own, or with "." among own (a whole-tree record), the whole tree
    ("."); otherwise own (or the zone's paths when own is empty), for a non-orc zone given own also the zone's owned
    test paths (_owned_tests), its deps' (orc, no lane, has none) and the root files, with globs expanded, and for a
    non-orc zone given own on a team that runs ccjin, the lane's jin.toml (lane_jin_toml: <lane path>/jin.toml; none
    for a lane at the root), only when the commit's tree tracks it; then, with a checks_folder on a team that runs
    ccjin, the covers of the checks those paths fall under (cover_paths, run in checks_folder; one pass, so covers of
    covers are not chased), each with one trailing "/" stripped, a glob expanded and a literal kept only when the tree
    tracks it as a file or a parent folder of one; then every conftest.py the tree tracks on the way
    from the root down to each path's parent folder, duplicates dropped. The files come from the tree of one commit,
    read in team.repo with codeteam_jj.file_list, so a file the zone's commit has and the main checkout lacks is
    found: `at` as a git revision (None: zone/<zone>'s tip). A glob gives its matches among the tree's files and their
    parent folders, sorted. A literal is kept, as given, only when the tree has it (one trailing "/" stripped,
    normalised) as a file or a parent folder of one; a dropped one is named on stderr with the zone and commit, and
    the folder dies only when no path remains. A literal own path the zone does not own (a request's explicit path)
    is kept unchecked."""
    if zone == "orc" and (not own or "." in own):
        return ["."]
    patterns = [*(own or team.zones[zone]), *_owned_tests(team, zone, own),
                *(p for dep in host.lane_deps(team, zone) for p in team.zones.get(dep, [])), *team.c("root_files", [])]
    commit = _zone_tip(team, zone) if at is None else at
    files = host.codeteam_jj.file_list(team.repo, commit)
    tree = _Tree(files)
    if zone != "orc" and own:
        # Only a lane jin.toml the tree tracks is added: ccwuji's need refuses a path the repository lacks.
        patterns += [p for p in host.lane_jin_toml(host.lane_rec(team, zone).get("path"), host.runs_ccjin(team))
                     if p in tree.files]
    # A pattern the commit lacks is dropped, but for a request's explicit own path: the folder's sparse set takes
    # paths, and ccwuji refuses a missing one.
    requested = set(own or []) - set(team.zones.get(zone, []))
    paths = [match for p in patterns for match in _pattern_paths(p, tree, zone, commit, requested)]
    if not paths:
        host.die(f"zone {zone} has no paths for its folder: its owns, deps and root_files are not in commit {commit}")
    if checks_folder is not None and host.runs_ccjin(team):
        paths += _covers(host.cover_paths(checks_folder, paths), tree)
    # A test folder's conftest.py sets up its imports (tests/unit/conftest.py puts the folder's own share/ first on
    # sys.path); without it a test in the folder imports the design checkout's copy instead.
    conftests = [str(d / "conftest.py") for p in paths for d in reversed(PurePosixPath(p).parents)
                 if str(d / "conftest.py") in tree.files]
    return list(dict.fromkeys([*paths, *conftests]))


def _pattern_paths(pattern: str, tree: _Tree, zone: str, commit: str, requested: set[str]) -> list[str]:
    """A glob's matches; a literal as given when requested or in the tree, else nothing and one stderr line."""
    if any(ch in pattern for ch in "*?["):
        return _glob(pattern, tree)
    if pattern in (".", "./") and pattern not in requested and tree.files:
        return ["."]        # the whole tree; known never holds the root, and callers test for "." itself
    if pattern in requested or str(PurePosixPath(pattern)) in tree.known:   # drops a trailing "/" and a leading "./"
        return [pattern]
    print(f"zone {zone}: {pattern} is not in commit {commit}; left out of its folder", file=sys.stderr)
    return []


def _covers(covers: list[str], tree: _Tree) -> list[str]:
    """The covers as sparse paths: a glob as its matches, a literal only when the tree has it as a file or a folder,
    since the folder's sparse set refuses a path the commit lacks."""
    paths = [c[:-1] if c.endswith("/") else c for c in covers]
    return [match for c in paths for match in (_glob(c, tree) if any(ch in c for ch in "*?[") else [c])
            if match in tree.known]


def _owned_tests(team: Team, zone: str, own: list[str] | None) -> list[str]:
    """The zone's owns entries with a "tests" path part, when a non-orc zone's folder is cut to its own paths: a
    narrow request folder still holds the tests its zone owns. With no own the zone's owns are all taken already."""
    if zone == "orc" or not own:
        return []
    return [p for p in team.zones.get(zone, []) if "tests" in PurePosixPath(p).parts]


def _zone_tip(team: Team, zone: str) -> str:
    """zone/<zone>'s commit id, read from git."""
    ref = host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/zone/{zone}^{{commit}}", check=False)
    if ref.returncode:
        host.die(f"zone {zone} has no branch zone/{zone} to read its folder paths from")
    return ref.stdout.strip()


class _Tree:
    """A commit's file list, read once for all of a folder's globs and conftest checks: the files as a set, and the
    files with their parent folders, each once (known), and grouped by their number of `/`, since a glob part matches
    one path part and so only paths of its own depth can match."""

    def __init__(self, files: list[str]) -> None:
        self.files = set(files)
        self.known = set([*files, *(str(d) for f in files for d in PurePosixPath(f).parents if d.name)])
        self.by_depth: dict[int, list[str]] = {}
        for path in sorted(self.known):
            self.by_depth.setdefault(path.count("/"), []).append(path)


def _glob(pattern: str, tree: _Tree) -> list[str]:
    """The pattern's matches, sorted, as glob.glob gives them on disk: among the listed files and their parent
    folders."""
    return sorted(host.owned_glob_matches([pattern], tree.by_depth.get(pattern.count("/"), [])))

from __future__ import annotations

import posixpath
import sys
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from dan.landing.checks.selection import named_checks
from dan.landing.folders.roots import cover_paths
from dan.manifest.reader import runs_ccjin
from dan.landing.landing.roots import lane_rec
from dan.landing.shared.commands import die, git
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def lane_deps(team: Team, zone: str) -> list[str]:
    """The zones named in the lane's optional deps list; lanes are named as Team._zones names them."""
    for lane in team.m.get("lanes", []):
        if "glob" not in lane and (lane.get("name") or posixpath.basename(lane.get("path", ".").strip("/") or ".")) == zone:
            return lane.get("deps", [])
    return []


def zone_folder_paths(ports: LandingPorts, team: Team, zone: str, own: list[str] | None = None, at: str | None = None,
                      checks_folder: Path | None = None) -> list[str]:
    """A zone folder's sparse paths: for orc with no own, or with "." among own (a whole-tree record), the whole tree
    ("."); otherwise own (or the zone's paths when own is empty), for a non-orc zone given own also the zone's owned
    test paths (_owned_tests), its deps' (orc, no lane, has none) and the root files, with globs expanded, and for a
    non-orc zone given own on a team that runs ccjin, the lane's jin.toml (lane_jin_toml: <lane path>/jin.toml; none
    for a lane at the root), only when the commit's tree tracks it; then, with a checks_folder on a team that runs
    Jin 1, the run directories, covers and inputs of matching and explicitly named checks (one pass), each
    with one trailing "/" stripped, a glob expanded and a literal kept only when the tree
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
                *(p for dep in lane_deps(team, zone) for p in team.zones.get(dep, [])), *team.c("root_files", [])]
    commit = _zone_tip(ports, team, zone) if at is None else at
    files = ports.history.file_list(team.repo, commit)
    tree = SparseTree(files)
    if zone != "orc" and own:
        # Only a lane jin.toml the tree tracks is added: ccwuji's need refuses a path the repository lacks.
        patterns += [p for p in lane_jin_toml(lane_rec(team, zone).get("path"), runs_ccjin(team))
                     if p in tree.files]
    # A pattern the commit lacks is dropped, but for a request's explicit own path: the folder's sparse set takes
    # paths, and ccwuji refuses a missing one.
    requested = set(own or []) - set(team.zones.get(zone, []))
    paths = [match for p in patterns for match in _pattern_paths(p, tree, zone, commit, requested)]
    if not paths:
        die(ports, f"zone {zone} has no paths for its folder: its owns, deps and root_files are not in commit {commit}")
    if checks_folder is not None and not jin2(team.m) and runs_ccjin(team):
        ids = {key for level in named_checks(team, zone).values() for key in level}
        # Even a narrow cut runs its zone's checks. Do not recursively select on the inputs they add.
        scope = list(dict.fromkeys([*paths, *tree.expand(team.zones.get(zone, []))]))
        selectors = [str(PurePosixPath(p)) for p in scope]
        paths += tree.expand(cover_paths(ports, checks_folder, selectors, tracked=tree.files, ids=ids))
    # A test folder's conftest.py sets up its imports (tests/unit/conftest.py puts the folder's own share/ first on
    # sys.path); without it a test in the folder imports the design checkout's copy instead.
    conftests = [str(d / "conftest.py") for p in paths for d in reversed(PurePosixPath(p).parents)
                 if str(d / "conftest.py") in tree.files]
    return list(dict.fromkeys([*paths, *conftests]))


def _pattern_paths(pattern: str, tree: SparseTree, zone: str, commit: str, requested: set[str]) -> list[str]:
    """A glob's matches; a literal as given when requested or in the tree, else nothing and one stderr line."""
    if any(ch in pattern for ch in "*?["):
        return _glob(pattern, tree)
    if pattern in (".", "./") and pattern not in requested and tree.files:
        return ["."]        # the whole tree; known never holds the root, and callers test for "." itself
    if pattern in requested or str(PurePosixPath(pattern)) in tree.known:   # drops a trailing "/" and a leading "./"
        return [pattern]
    print(f"zone {zone}: {pattern} is not in commit {commit}; left out of its folder", file=sys.stderr)
    return []


def _owned_tests(team: Team, zone: str, own: list[str] | None) -> list[str]:
    """The zone's owns entries with a "tests" path part, when a non-orc zone's folder is cut to its own paths: a
    narrow request folder still holds the tests its zone owns. With no own the zone's owns are all taken already."""
    if zone == "orc" or not own:
        return []
    return [p for p in team.zones.get(zone, []) if "tests" in PurePosixPath(p).parts]


def _zone_tip(ports: LandingPorts, team: Team, zone: str) -> str:
    """zone/<zone>'s commit id, read from git."""
    ref = git(ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/zone/{zone}^{{commit}}", check=False)
    if ref.returncode:
        die(ports, f"zone {zone} has no branch zone/{zone} to read its folder paths from")
    return ref.stdout.strip()


class SparseTree:
    """A commit's file list, read once for all of a folder's globs and conftest checks: the files as a set, and the
    files with their parent folders, each once (known), and grouped by their number of `/`, since a glob part matches
    one path part and so only paths of its own depth can match."""

    def __init__(self, files: list[str]) -> None:
        self.files = set(files)
        self.under: dict[str, list[str]] = {}
        for file in files:
            for parent in PurePosixPath(file).parents:
                if parent.name:
                    self.under.setdefault(str(parent), []).append(file)
        self.known = self.files | self.under.keys()
        self.by_depth: dict[int, list[str]] = {}
        for path in sorted(self.known):
            self.by_depth.setdefault(path.count("/"), []).append(path)

    def expand(self, patterns: list[str]) -> list[str]:
        """Only actual files and directories can be given to Wuji, even for literal inputs."""
        paths = [str(PurePosixPath(pattern)) for pattern in patterns]
        return [match for p in paths for match in (_glob(p, self) if any(c in p for c in "*?[") else [p])
                if match in self.known]

    def input_files(self, patterns: list[str]):
        """Use the same expansion at join. Check each selected directory down to its tracked leaves."""
        for path in self.expand(patterns):
            yield from self.under.get(path, [path])


def _glob(pattern: str, tree: SparseTree) -> list[str]:
    """The pattern's matches, sorted, as glob.glob gives them on disk: among the listed files and their parent
    folders."""
    return sorted(owned_glob_matches([pattern], tree.by_depth.get(pattern.count("/"), [])))


def lane_jin_toml(path: str | None, ccjin: bool) -> list[str]:
    """The lane's own jin.toml, which a folder zone of a ccjin team keeps in its zone path
    (SPEC-tatertot-stage5-2026-11-22.md:346-347): ["<path>/jin.toml"] when the team runs ccjin and the lane's path
    is a folder; [] otherwise, and for a lane at the root (None, "" or "."), whose jin.toml is the top one. Its caller,
    zone_folder_paths, keeps the path only when the commit it reads tracks the file."""
    folder = (path or "").strip("/")
    return [f"{folder}/jin.toml"] if ccjin and folder not in ("", ".") else []


def owned_glob_matches(owns: list[str], paths: list[str]) -> list[str]:
    """The paths that one of owns' wildcard entries (* ? [) matches, in paths' order, once each. A match is
    component by component: the same number of `/` parts, each part fnmatchcase'd, so `*` never crosses a `/`
    (`tests/x/test_*` matches `tests/x/test_a.py`, not `tests/x/sub/test_b.py`), and a part starting with "." only
    by a pattern part starting with ".", as glob.glob matches dot names. Entries without a wildcard match
    nothing here. zone_folder_paths expands a folder's globs with it over a commit's file list (and its folders)."""
    patterns = [entry.split("/") for entry in owns if any(ch in entry for ch in "*?[")]
    return list(dict.fromkeys(path for path in paths if _matches(path.split("/"), patterns)))


def _matches(parts: list[str], patterns: list[list[str]]) -> bool:
    return any(len(parts) == len(pattern) and all(map(_part_matches, parts, pattern)) for pattern in patterns)


def _part_matches(part: str, pattern: str) -> bool:
    return part.startswith(".") == pattern.startswith(".") and fnmatchcase(part, pattern)

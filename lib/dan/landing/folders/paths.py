from __future__ import annotations

import posixpath
import sys
from collections.abc import Callable
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from dan.landing.folders.workspace_members import workspace_members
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


def zone_folder_paths(ports: LandingPorts, team: Team, zone: str, own: list[str] | None = None, at: str | None = None) -> list[str]:
    if zone == "orc" and (not own or "." in own):
        return ["."]
    patterns = [*(own or team.zones[zone]), *_owned_tests(team, zone, own),
                *(p for dep in lane_deps(team, zone) for p in team.zones.get(dep, [])), *team.c("root_files", [])]
    commit = _zone_tip(ports, team, zone) if at is None else at
    files = ports.history.file_list(team.repo, commit)
    tree = SparseTree(files)
    if jin2(team.m) and "jin.toml" in tree.files:
        patterns.append("jin.toml")
    requested = set(own or []) - set(team.zones.get(zone, []))
    paths = [match for p in patterns for match in _pattern_paths(p, tree, zone, commit, requested)]
    if not paths:
        die(ports, f"zone {zone} has no paths for its folder: its owns, deps and root_files are not in commit {commit}")
    paths.extend(_crate_paths(paths, tree, lambda name: ports.git_history.blob(str(team.repo), f"{commit}:{name}")))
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


def _crate_paths(paths: list[str], tree: SparseTree, read: Callable[[str], bytes]) -> list[str]:
    """What cargo needs to load the workspaces the paths reach: each path's own crate, the workspace's manifest and
    lock, and every workspace member's manifest and src. read gives a tracked file's content at the commit."""
    selected = list(map(PurePosixPath, paths))
    if PurePosixPath(".") in selected:
        return []
    candidates, workspaces = [], []
    for path in selected:
        roots = [d for d in (path, *path.parents) if str(d / "Cargo.toml") in tree.files]
        if roots:
            crate, workspace = roots[0], roots[-1]
            candidates.extend((crate / "src", crate / "Cargo.toml", workspace / "Cargo.toml", workspace / "Cargo.lock"))
            workspaces.append(workspace)
    for workspace in dict.fromkeys(workspaces):
        members = workspace_members(read(str(workspace / "Cargo.toml")), workspace, tree.expand)
        candidates.extend(member / name for member in members for name in ("Cargo.toml", "src"))
    return _uncovered(candidates, set(selected), tree)


def _uncovered(candidates: list[PurePosixPath], covered: set[PurePosixPath], tree: SparseTree) -> list[str]:
    added = []
    for candidate in candidates:
        if str(candidate) in tree.known and covered.isdisjoint((candidate, *candidate.parents)):
            added.append(str(candidate))
            covered.add(candidate)
    return added


def _glob(pattern: str, tree: SparseTree) -> list[str]:
    """The pattern's matches, sorted, as glob.glob gives them on disk: among the listed files and their parent
    folders."""
    return sorted(owned_glob_matches([pattern], tree.by_depth.get(pattern.count("/"), [])))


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

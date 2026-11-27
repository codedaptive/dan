from __future__ import annotations

from pathlib import Path, PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_folder_paths(team: Team, zone: str, own: list[str] | None = None, at: str | None = None) -> list[str]:
    """A zone folder's sparse paths: for orc with no own, or with "." among own (a whole-tree record), the whole tree
    ("."); otherwise own (or the zone's paths when own is empty), for a non-orc zone given own also the zone's owned
    test paths (_owned_tests), its deps' (orc, no lane, has none) and the root files, with globs expanded, then every
    conftest.py on the way from the root down to each path's parent folder, then the files outside them that their
    tests load (loaded_test_files), duplicates dropped. The files come from the tree of `at`, a jj revision evaluated
    in team.repo (None: git branch zone/<zone>), resolved once to a commit id, which both the file list and the test
    sources are read at, so a file the zone's commit has and the main checkout lacks is found; a glob gives its
    matches among those files and their parent folders, sorted, and a conftest.py counts when that tree has it. Under
    history "mr" both come from team.repo's disk instead and no test loads are added: mr folders are not jj
    workspaces."""
    if zone == "orc" and (not own or "." in own):
        return ["."]
    patterns = [*(own or team.zones[zone]), *_owned_tests(team, zone, own),
                *(p for dep in host.lane_deps(team, zone) for p in team.zones.get(dep, [])), *team.c("root_files", [])]
    commit = None if host.codeteam_jj.history() == "mr" else _commit_at(team, zone, at)
    files = None if commit is None else host.codeteam_jj._jj(["--ignore-working-copy", "file", "list", "-r", commit],
                                                             team.repo, host.jj_config(team), None).stdout.splitlines()
    # A pattern that matches nothing is dropped: jj's sparse set takes paths, not patterns.
    paths = [match for p in patterns for match in (_glob(team, p, files) if any(ch in p for ch in "*?[") else [p])]
    if not paths:
        host.die(f"zone {zone} has no paths for its folder: its owns, deps and root_files match nothing")
    # A test folder's conftest.py sets up its imports (tests/unit/conftest.py puts the folder's own share/ first on
    # sys.path); without it a test in the folder imports the design checkout's copy instead.
    conftests = [str(d / "conftest.py") for p in paths for d in reversed(PurePosixPath(p).parents)
                 if _has(team, str(d / "conftest.py"), files)]
    loaded = [] if files is None else host.loaded_test_files(team, commit, paths, files)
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


def _glob(team: Team, pattern: str, files: list[str] | None) -> list[str]:
    """The pattern's matches, sorted, as glob.glob gives them on disk: among the listed files and their parent
    folders, or on team.repo's disk when files is None (history "mr")."""
    if files is None:
        return sorted(host.glob.glob(pattern, root_dir=team.repo))
    folders = [str(d) for f in files for d in PurePosixPath(f).parents if d.name]
    return sorted(host.owned_glob_matches([pattern], [*files, *folders]))


def _has(team: Team, path: str, files: list[str] | None) -> bool:
    return (Path(team.repo) / path).is_file() if files is None else path in files

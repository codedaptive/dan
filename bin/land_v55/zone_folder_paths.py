from __future__ import annotations

from pathlib import Path, PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_folder_paths(team: Team, zone: str, own: list[str] | None = None) -> list[str]:
    """A zone folder's sparse paths: for orc, own exactly as given, else the whole tree ("."); otherwise own (or the
    zone's paths when own is empty), its deps' and the root files, with globs expanded, then every conftest.py in
    team.repo on the way from the root down to each path's parent folder, duplicates dropped."""
    if zone == "orc":
        return list(own) if own else ["."]
    patterns = [*(own or team.zones[zone]), *(p for dep in host.lane_deps(team, zone) for p in team.zones.get(dep, [])),
                *team.c("root_files", [])]
    # A pattern that matches nothing is dropped: jj's sparse set takes paths, not patterns.
    paths = [match for p in patterns
             for match in (sorted(host.glob.glob(p, root_dir=team.repo)) if any(ch in p for ch in "*?[") else [p])]
    if not paths:
        host.die(f"zone {zone} has no paths for its folder: its owns, deps and root_files match nothing")
    # A test folder's conftest.py sets up its imports (tests/unit/conftest.py puts the folder's own share/ first on
    # sys.path); without it a test in the folder imports the design checkout's copy instead.
    conftests = [str(d / "conftest.py") for p in paths for d in reversed(PurePosixPath(p).parents)
                 if (Path(team.repo) / d / "conftest.py").is_file()]
    return list(dict.fromkeys([*paths, *conftests]))

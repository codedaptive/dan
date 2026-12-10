from __future__ import annotations

from pathlib import PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def request_folder_target(team: Team, rec: dict) -> list[str]:
    """The paths a v5.5 request folder should hold for the record's own paths, in order, each once. The own paths are
    the record's cut_paths (the zone's owns when it is None; orc has none) and its paths; a record without cut_paths
    gives its paths alone. zone_folder_paths adds to them its zone's owned test paths, its deps' paths, the root files
    the conftest.py files above them and, on a ccjin team, the covers of the checks those paths fall under (read from
    ccjin in the request folder, whose HEAD that commit is), with globs expanded, so a file matching them that joined
    since the cut is in the list; an orc whole-tree folder stays whole. It reads at the folder's HEAD commit, and only
    the paths that commit has are kept: "." and its files and their parent folders. Then come the generated files its
    changed inputs give (generated_targets)."""
    own = rec["paths"]
    if "cut_paths" in rec:
        cut = team.zones.get(rec["zone"], []) if rec["cut_paths"] is None else rec["cut_paths"]
        own = list(dict.fromkeys([*cut, *own]))
    at = host.git(rec["tree"], "rev-parse", "HEAD").stdout.strip()
    paths = host.zone_folder_paths(team, rec["zone"], own, at=at, checks_folder=host.Path(rec["tree"]))
    return list(dict.fromkeys([*_in_commit(team, paths, at), *host.generated_targets(team, rec)]))


def _in_commit(team: Team, paths: list[str], at: str) -> list[str]:
    # zone_folder_paths returns literal own, dep and root-file paths unchecked (its covers, the lane's jin.toml and the
    # conftest.py files are checked against the tree), and ccwuji's need refuses a path the commit lacks. The tree lists
    # files only, so a folder is known by a file under it.
    files = host.codeteam_jj.file_list(team.repo, at)
    present = {".", *files, *(str(d) for f in files for d in PurePosixPath(f).parents)}
    return [p for p in paths if p.rstrip("/") in present]

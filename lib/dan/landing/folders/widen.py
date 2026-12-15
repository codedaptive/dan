from __future__ import annotations

from pathlib import Path, PurePosixPath

from dan.landing.docs_pass.assessment import guard_walls
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.zones import ccwuji_folder_retry
from dan.landing.queue.walls import crossing_files
from dan.landing.shared.commands import git
from dan.paths.sparse import in_sparse
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def widen_request_folder(ports: LandingPorts, team: Team, rec: dict) -> tuple[str, ...]:
    """Add to a v5.5 request folder the paths request_folder_target gives for the record that uncovered_paths still
    finds missing (a path the record already holds and the folder already checks out is skipped), and return those
    added: the sparse paths the folder holds after the widen that it did not before, in sparse_list's order. When none
    is missing, widen_folder is not called.
    Each try is refused at once when ccwuji's folders lock (`ccwuji need` takes it) is held, and after ccwuji's own
    ~10 s wait when its op-log lock is (widen_folder's wait=False); ccwuji_folder_retry then calls it again with no
    deadline, printing once whose lock it waits for. The sparse set is read before the first try, so a path a try
    added before it met the busy lock is still reported. When the target differs from the record's paths, the record
    takes it once the widen has returned (uncommitted reads rec["paths"]); a failed widen saves nothing."""
    target = request_folder_target(ports, team, rec)
    lib = ports.workflow
    before = set(lib.sparse_list(rec["tree"]))
    missing = lib.uncovered_paths(rec["tree"], target, before, rec["paths"], recorded_folders=False)
    if missing:
        ccwuji_folder_retry(ports,
            lambda: lib.widen_folder(rec["tree"], missing, wait=False),
            f"folder-widen {rec['wo']}" if "wo" in rec else f"folder-widen {rec['tree']}",
        )
    added = tuple(path for path in lib.sparse_list(rec["tree"]) if path not in before)
    if target != rec["paths"]:
        rec["paths"] = target
        team.save_wo(rec)
    return added


def request_folder_target(ports: LandingPorts, team: Team, rec: dict) -> list[str]:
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
    at = git(ports, rec["tree"], "rev-parse", "HEAD").stdout.strip()
    paths = zone_folder_paths(ports, team, rec["zone"], own, at=at, checks_folder=Path(rec["tree"]))
    return list(dict.fromkeys([*_in_commit(ports, team, paths, at), *generated_targets(ports, team, rec)]))


def _in_commit(ports: LandingPorts, team: Team, paths: list[str], at: str) -> list[str]:
    # zone_folder_paths keeps a request's explicit own path (a literal the zone does not own) unchecked, and ccwuji's
    # need refuses a path the commit lacks, so it is dropped here. The tree lists files only, so a folder is known by
    # a file under it.
    files = ports.workflow.file_list(team.repo, at)
    present = {".", *files, *(str(d) for f in files for d in PurePosixPath(f).parents)}
    return [p for p in paths if p.rstrip("/") in present]


def generated_targets(ports: LandingPorts, team: Team, rec: dict) -> list[str]:
    """The repo files outside a request folder's sparse paths it should gain because the request changed an input of
    the manifest's [land] generated table (SPEC v5.5 §18 item 2), in the base's tree order: each generated file past
    the zone's walls that crossing_files gives for the folder's changed paths alone (so never one the orchestrator
    owns). Changed means differing from the record's base in the working tree, committed or not, inside the sparse paths
    (git sees every file outside them as deleted), or untracked. Nothing without the table, the zone's walls or a
    change."""
    generated = ports.generated_key(team.manifest)
    if not generated:
        return []
    walls = guard_walls(ports, team, rec["zone"])
    if walls is None:
        return []
    changed = [
        p for p in _names(ports, rec["tree"], "diff", "--name-only", "-z", rec["base"]) if in_sparse(p, rec["paths"])
    ]
    changed += _names(ports, rec["tree"], "ls-files", "-z", "--others", "--exclude-standard")
    if not changed:
        return []
    candidates = [
        p
        for p in _names(ports, team.repo, "ls-tree", "-r", "-z", "--name-only", rec["base"])
        if not in_sparse(p, rec["paths"])
    ]
    # One pass over every candidate keeps the scan cheap, but there an input may match another candidate, so it gives
    # a superset; each survivor is then checked against the changed paths alone.
    superset = crossing_files([*changed, *candidates], walls, generated)
    return [c for c in candidates if c in superset and c in crossing_files([*changed, c], walls, generated)]


def _names(ports: LandingPorts, cwd, *args: str) -> list[str]:
    """The NUL-separated paths a git command prints in cwd."""
    return [p for p in git(ports, cwd, *args).stdout.split("\0") if p]

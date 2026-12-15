"""record_tool_check: the row a tool-check run in a request folder leaves for its join (SPEC v5.5 §5 step 1)."""

from __future__ import annotations

import hashlib
import posixpath
from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.context import tool_check_base, tool_check_key
from dan.landing.folders.changes import uncommitted
from dan.manifest.reader import runs_ccjin
from dan.landing.records.lines import append_row
from dan.landing.shared.commands import git, now
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_tool_check(ports: LandingPorts, team: Team, top: Path, wo: str | None, paths: list[str], code: int) -> None:
    """Append {"tree": top's HEAD^{tree}, "own_diff": own_diff_hash against tool_check_base, given the record's paths,
    "exit": code, "commit": HEAD, "time": now()} to the work order's tool-check record (append_tool_check) under
    tool_check_key(team, top, wo). A path-limited check counts only if its paths cover every non-deleted file in
    the request's own diff. Nothing is recorded when the key names no work order record (team.wo_file; a zone folder
    or the integration folder), or when the folder holds an uncommitted change inside the record's paths (uncommitted,
    the zone tool's root test records aside; on a team that runs ccjin, a change under validation/jin/ aside too,
    since ccjin writes receipts there after the check). A row that cannot be written prints one stderr line; the
    check's exit stands either way."""
    try:
        key = tool_check_key(ports, team, top, wo)
        rec = read_json(ports.files, team.wo_file(key))
        if not isinstance(rec, dict) or _dirty(ports, team, top, rec):
            return
        base = tool_check_base(ports, team, top)
        rec_paths = rec.get("paths")
        if paths and not paths_cover_own_diff(ports, team, top, base, paths, rec_paths):
            return
        row = {
            "tree": git_stdout(ports, top, "rev-parse", "HEAD^{tree}"),
            "own_diff": own_diff_hash(ports, team, top, base, rec_paths),
            "exit": code,
            "commit": git_stdout(ports, top, "rev-parse", "HEAD"),
            "time": now(ports),
        }
        append_tool_check(ports, team, key, row)
    except (OSError, RuntimeError) as e:
        ports.error(f"tool-check: result not recorded: {e}")


def _dirty(ports: LandingPorts, team: Team, top: Path, rec: dict) -> bool:
    """Whether top holds an uncommitted change that keeps the run from being recorded."""
    lines = uncommitted(ports, {"tree": str(top), "paths": rec.get("paths")}, except_records=True).splitlines()
    if not jin2(team.m) and runs_ccjin(team):
        lines = [
            line for line in lines if not all(path.startswith("validation/jin/") for path in line[3:].split(" -> "))
        ]
    return bool(lines)


def append_tool_check(ports: LandingPorts, team: Team, wo: str, row: dict) -> None:
    """Append row as one JSON line to <team.dir>/checks/<wo>.jsonl, the folder made when missing, under the flock on
    checks/.lock (file_lock), so two runs' rows never interleave. Raises OSError when it cannot be written."""
    checks = team.dir / "checks"
    ports.files.ensure_folder(checks)
    with ports.file_lock(checks / ".lock"):
        append_row(ports.files, checks / f"{wo}.jsonl", row)


def own_commit_files(ports: LandingPorts, team: Team, top: Path, base: str, paths: list[str] | None) -> list[str]:
    """Return the git pathspecs shared by the request's diff fingerprint and tool-check coverage."""
    files = ["."]
    if paths and (merges := git_stdout(ports, top, "rev-list", "--merges", "--parents", f"{base}..HEAD")):
        sides = [side for line in merges.splitlines() for side in line.split()[2:]]
        own = git_stdout(
            ports, top, "log", "-z", "--no-merges", "--name-only", "--format=", "HEAD", "--not", base, *sides
        )
        files = sorted({*paths, *(f":(literal){name}" for name in own.split("\0") if name)})
    if not jin2(team.m) and runs_ccjin(team):
        files.append(":(exclude)validation/jin")
    return files


def own_diff_hash(ports: LandingPorts, team: Team, top: Path, base: str, paths: list[str] | None = None) -> str:
    """The sha256 hex digest of `git diff --no-ext-diff --no-color <base> HEAD` run in top, every line starting
    "index " removed (its blob ids change when a rebase changes a file around the request's lines). The pathspec is
    the whole folder ("."), except when paths (the request's paths) are given and HEAD's history above base holds a
    merge: a partner request's folder sits on a merge with the partner zones' sides, so the pathspec is its paths
    plus every file its own commits touch (the non-merge commits above base that no partner side, a merge's second
    or later parent, reaches; below or above the merge), which keeps the partner's other files out of the
    fingerprint and the request's own lines past its paths in. A linear folder's whole diff is its own. On a team
    that runs ccjin (runs_ccjin) the pathspec also leaves out validation/jin/, the receipts that ride the commits.
    Raises RuntimeError when git fails (git_stdout)."""
    diff = git_stdout(
        ports,
        top,
        "diff",
        "--no-ext-diff",
        "--no-color",
        base,
        "HEAD",
        "--",
        *own_commit_files(ports, team, top, base, paths),
    )
    kept = "\n".join(line for line in diff.splitlines() if not line.startswith("index "))
    return hashlib.sha256(kept.encode()).hexdigest()


def paths_cover_own_diff(
    ports: LandingPorts, team: Team, top: Path, base: str, paths: list[str], rec_paths: list[str] | None
) -> bool:
    """Whether the checked paths cover every non-deleted file in the request's own diff."""
    root = ports.files.resolve(top)
    checked = [posixpath.relpath(ports.files.resolve(Path(p)), root) for p in paths]
    names = own_diff_paths(ports, team, top, base, rec_paths, include_deleted=False)
    return all(any(Path(file).is_relative_to(path) for path in checked) for file in names)


def own_diff_paths(ports: LandingPorts, team: Team, top: Path, base: str, rec_paths: list[str] | None,
                   *, include_deleted: bool = True) -> list[str]:
    """Both sides of a rename can select a check. A path-limited tool run needs only the surviving side."""
    names = git_stdout(
        ports,
        top,
        "diff",
        "--name-only",
        "-z",
        "--no-renames",
        *([] if include_deleted else ["--diff-filter=d"]),
        base,
        "HEAD",
        "--",
        *own_commit_files(ports, team, top, base, rec_paths),
    )
    return list(filter(None, names.split("\0")))


def git_stdout(ports: LandingPorts, cwd: Path, *args: str) -> str:
    """The stdout of git args run in cwd (land's git, check off), stripped. Raises RuntimeError naming the command when
    git exits non-zero or cannot start."""
    try:
        run = git(ports, cwd, *args, check=False)
    except OSError as e:
        raise RuntimeError(f"git {args[0]}: {e}") from e
    if run.returncode:
        raise RuntimeError(f"git {' '.join(args)} exited {run.returncode} in {cwd}: {run.stderr.strip()}")
    return run.stdout.strip()

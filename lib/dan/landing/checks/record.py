"""record_tool_check: the row a tool-check run in a request folder leaves for its join (SPEC v5.5 §5 step 1)."""

from __future__ import annotations

import hashlib
import posixpath
from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.context import tool_check_base, tool_check_key
from dan.landing.checks.not_recorded import NotRecorded
from dan.landing.checks.own_commit_sides import own_commit_sides
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.folders.changes import uncommitted
from dan.landing.records.lines import append_row
from dan.landing.shared.commands import git, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_tool_check(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, paths: list[str], code: int, mode: str = "compare",
    *, did_not_build: list[str] | None = None, checked_head: str | RuntimeError | None = None,
    key: dict | None = None,
    root_files: list[str] | None = None,
) -> NotRecorded | None:
    """Append {"tree": top's HEAD^{tree}, "folder": str(top),
    "own_diff": own_diff_hash against tool_check_base, given the record's paths,
    "own_patch": hash of the request's sorted stable patch IDs,
    "exit": code, "mode": mode, "commit": HEAD, "time": now()}, with "root_files" when root_files is given (the root
    files a full-tree check read from that commit), to the work order's tool-check record (append_tool_check) under
    tool_check_key(team, top, wo). A path-limited check counts only if its paths cover every non-deleted file in
    the request's own diff. With key (a cctao run's check_key plus its added_lines), the row also holds key's
    rules_hash, cctao_version and added_lines, so a later run can reuse the pass only while they are unchanged.

    Return None when the row was written, or when none was due because the key names no work order record
    (team.wo_file; a zone folder or the integration folder). Otherwise nothing is recorded and the NotRecorded says
    why. It refuses the check when the folder holds an uncommitted change inside the record's paths (uncommitted, the
    zone tool's root test records aside), when checked_head holds an error reading HEAD before the check or a commit
    that no longer matches HEAD, and when git cannot be read or the row cannot be written. It does not refuse a
    path-limited check whose paths leave out part of the own diff."""
    try:
        order = tool_check_key(ports, team, top, wo)
        rec = read_json(ports.files, team.wo_file(order))
        if not isinstance(rec, dict):
            return None
        if _dirty(ports, top, rec):
            return NotRecorded(f"uncommitted changes in {top}", refuse=True)
        if isinstance(checked_head, RuntimeError):
            return NotRecorded(f"HEAD unreadable before the check: {checked_head}", refuse=True)
        commit = git_stdout(ports, top, "rev-parse", "HEAD")
        if checked_head is not None and commit != checked_head:
            return NotRecorded(f"HEAD moved from {checked_head} to {commit} during the check", refuse=True)
        base = tool_check_base(ports, team, top)
        rec_paths = rec.get("paths")
        if paths and not paths_cover_own_diff(ports, team, top, base, paths, rec_paths):
            return NotRecorded("the checked paths do not cover the request's own diff", refuse=False)
        row = {
            "tree": git_stdout(ports, top, "rev-parse", "HEAD^{tree}"),
            "folder": str(top),
            "own_diff": own_diff_hash(ports, team, top, base, rec_paths),
            "own_patch": own_patch_hash(ports, team, top, base),
            "exit": code,
            "mode": mode,
            **_optional_fields(did_not_build, key, root_files),
            "commit": commit,
            "time": now(ports),
        }
        append_tool_check(ports, team, order, row)
    except (OSError, RuntimeError) as e:
        return NotRecorded(str(e), refuse=True)
    return None


def _optional_fields(did_not_build: list[str] | None, key: dict | None, root_files: list[str] | None) -> dict:
    """The row's fields that only some runs have."""
    return {
        **({"did_not_build": did_not_build} if did_not_build else {}),
        **({name: key[name] for name in ("rules_hash", "cctao_version", "added_lines")} if key else {}),
        **({"root_files": root_files} if root_files is not None else {}),
    }


def _dirty(ports: LandingPorts, top: Path, rec: dict) -> bool:
    """Whether top holds an uncommitted change that keeps the run from being recorded. Raises RuntimeError when git
    status fails, which uncommitted reports on stderr and as SystemExit."""
    try:
        return bool(uncommitted(ports, {"tree": str(top), "paths": rec.get("paths")}, except_records=True))
    except SystemExit as e:
        raise RuntimeError(f"git status failed in {top}") from e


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
    if paths and (sides := own_commit_sides(ports, top, base)):
        own = git_stdout(
            ports, top, "log", "-z", "--no-merges", "--name-only", "--format=", "HEAD", "--not", base, *sides
        )
        files = sorted({*paths, *(f":(literal){name}" for name in own.split("\0") if name)})
    return files


def own_diff_hash(ports: LandingPorts, team: Team, top: Path, base: str, paths: list[str] | None = None) -> str:
    """The sha256 hex digest of `git diff --no-ext-diff --no-color <base> HEAD` run in top, every line starting
    "index " removed (its blob ids change when a rebase changes a file around the request's lines). The pathspec is
    the whole folder ("."), except when paths (the request's paths) are given and HEAD's history above base holds a
    merge: a partner request's folder sits on a merge with the partner zones' sides, so the pathspec is its paths
    plus every file its own commits touch (the non-merge commits above base that no partner side, a merge's second
    or later parent, reaches; below or above the merge), which keeps the partner's other files out of the
    fingerprint and the request's own lines past its paths in. A linear folder's whole diff is its own.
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

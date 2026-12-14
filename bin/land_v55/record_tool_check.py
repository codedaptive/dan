"""record_tool_check: the row a tool-check run in a request folder leaves for its join (SPEC v5.5 §5 step 1)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def record_tool_check(team: Team, top: Path, wo: str | None, paths: list[str], code: int) -> None:
    """Append {"tree": top's HEAD^{tree}, "own_diff": own_diff_hash against tool_check_base, given the record's paths,
    "exit": code, "commit": HEAD, "time": now()} to the work order's tool-check record (append_tool_check) under
    tool_check_key(team, top, wo). A path-limited check counts only if its paths cover every non-deleted file in
    the request's own diff. Nothing is recorded when the key names no work order record (team.wo_file; a zone folder
    or the integration folder), or when the folder holds an uncommitted change inside the record's paths (uncommitted,
    the zone tool's root test records aside; on a team that runs ccjin, a change under validation/jin/ aside too,
    since ccjin writes receipts there after the check). A row that cannot be written prints one stderr line; the
    check's exit stands either way."""
    try:
        key = host.tool_check_key(team, top, wo)
        rec = host.json_or_none(team.wo_file(key))
        if not isinstance(rec, dict) or _dirty(team, top, rec):
            return
        base = host.tool_check_base(team, top)
        rec_paths = rec.get("paths")
        if paths and not host.paths_cover_own_diff(team, top, base, paths, rec_paths):
            return
        row = {"tree": host.git_stdout(top, "rev-parse", "HEAD^{tree}"),
               "own_diff": host.own_diff_hash(team, top, base, rec_paths),
               "exit": code,
               "commit": host.git_stdout(top, "rev-parse", "HEAD"), "time": host.now()}
        host.append_tool_check(team, key, row)
    except (OSError, RuntimeError) as e:
        print(f"tool-check: result not recorded: {e}", file=host.sys.stderr)


def _dirty(team: Team, top: Path, rec: dict) -> bool:
    """Whether top holds an uncommitted change that keeps the run from being recorded."""
    lines = host.uncommitted({"tree": str(top), "paths": rec.get("paths")}, except_records=True).splitlines()
    if host.runs_ccjin(team):
        lines = [line for line in lines
                 if not all(path.startswith("validation/jin/") for path in line[3:].split(" -> "))]
    return bool(lines)

import json
from collections.abc import Callable
from pathlib import Path

from dan.failures.append_unless_logged import append_unless_logged
from dan.failures.log_unreadable_records import log_unreadable_records
from dan.hooks.session import Session
from dan.model.dan_version import dan_version
from dan.model.dirty_folder import DirtyFolder
from dan.model.fault_record import FaultRecord
from dan.model.new_stored_names import NEW_STORED
from dan.paths.fault_log import fault_log_path

_RECORD_SUFFIXES = (".retired.json", ".landed.json", ".json")


def _record_folder(wo: Path, rows: tuple[DirtyFolder, ...], record: str) -> Path | None:
    name = Path(record).name
    stem = next(name.removesuffix(suffix) for suffix in _RECORD_SUFFIXES if name.endswith(suffix))
    folders = (Path(row.folder) for row in rows if row.why == "unreadable-record")
    return next((folder for folder in folders if folder.name == stem and folder.parent.parent == wo), None)


def _send_note(ctx: Session, rows: tuple[DirtyFolder, ...], fault: FaultRecord) -> None:
    try:
        folder = _record_folder(ctx.TEAM_ROOT / "wo", rows, fault.folder)
        text = f"The work order record {fault.folder} is unreadable and a fault line was logged"
        text += f"; its folder {folder} is still on disk, so clean it with make zone-clean." if folder else "."
        ctx.ports.proc.spawn_detached([
            str(ctx.CT_HOME / "v2" / "bin" / "codeteam2"), "say", str(ctx.manifest), "general", NEW_STORED.sender,
            "NOTE", folder.parent.name if folder else "orc", text])
    except Exception as error:
        print(f"Could not send the NOTE about {fault.folder}: {_one_line(error)}.", file=ctx.stderr)


def _one_line(error: Exception) -> str:
    return " ".join(str(error).split())


def _log_check_fault(ctx: Session, records: Path | None) -> bool:
    try:
        append_unless_logged(ctx.ports.files, ctx.ports.clock, fault_log_path(ctx.HOME), tool="ccdan",
                             version=dan_version(), reason="dirty-folders-check",
                             folder=str(records if records is not None else ctx.SWT), minutes_lost=0)
    except Exception:
        return False
    return True


def lead_start_gate(ctx: Session, tool_input: dict, dirty_folders: Callable | None) -> bool:
    if tool_input.get("subagent_type") != "request-lead" or dirty_folders is None:
        return False
    records = ctx.TEAM_ROOT / "land" / "wo" if ctx.TEAM_ROOT is not None else None
    try:
        if records is None:
            raise ValueError("TEAM_ROOT is unset")
        scan = dirty_folders(ctx.ports.files, ctx.ports.git, records)
    except Exception as error:
        unlogged = "" if _log_check_fault(ctx, records) else " The fault line could not be written."
        print(f"Dirty-folders check could not run: {_one_line(error)}. Allowing the lead start.{unlogged}",
              file=ctx.stderr)
        return False
    try:
        logged = log_unreadable_records(ctx.ports.files, ctx.ports.clock, fault_log_path(ctx.HOME), records, scan)
    except Exception as error:
        print(f"Could not log the unreadable work order records: {_one_line(error)}.", file=ctx.stderr)
        logged = ()
    for fault in logged:
        _send_note(ctx, scan.rows, fault)
    if not scan.rows:
        return False

    lines = [f"{row.folder}: {row.why}; clean with: {row.command}" for row in scan.rows]
    lines.append("Run the clean command(s) above, then start the lead again.")
    ctx.output(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "\n".join(lines),
    }}))
    return True

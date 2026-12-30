from collections.abc import Callable
from pathlib import Path

from dan.failures.append_unless_logged import append_unless_logged
from dan.failures.log_unreadable_records import log_unreadable_records
from dan.hooks.agent_effort_guard.one_line import one_line
from dan.hooks.agent_effort_guard.send_note import send_note
from dan.hooks.pretool_deny import pretool_deny
from dan.hooks.session import Session
from dan.model.dan_version import dan_version
from dan.model.dirty_folder import DirtyFolder
from dan.model.fault_record import FaultRecord
from dan.paths.fault_log import fault_log_path

_RECORD_SUFFIXES = (".retired.json", ".landed.json", ".json")


def _published(row: DirtyFolder) -> bool:
    return row.why != "unreadable-record" and row.state == "published" and bool(row.zone)


def _blocks(ctx: Session, row: DirtyFolder) -> bool:
    if row.why == "unreadable-record":
        return True
    return row.state in ("published", "retired-before-join") and bool(row.zone) and row.zone == ctx.ZONE


def _failure(row: DirtyFolder) -> str:
    return ": ".join(part for part in ("landing failed", row.step, row.reason) if part)


def _line(row: DirtyFolder, blocks: bool) -> str:
    if blocks or _published(row):
        owner = "" if blocks else f"{row.zone} to "
        return f"{row.folder}: {row.why}; {owner}clean with: {row.command}"
    status = _failure(row) if row.state == "failed" else row.state
    instruction = "" if row.state == "retired-before-join" else ", leave it in place"
    return f"{row.folder}: {row.why}; {status}{instruction}"


def _notice(row: DirtyFolder) -> tuple[str, str] | None:
    if row.state == "failed":
        return "orc", f"{row.folder}: {_failure(row)}."
    if not row.zone:
        return None
    if _published(row):
        return row.zone, f"{row.folder} is published but still on disk; clean it now with {row.command}."
    if row.state == "retired-before-join":
        return row.zone, f"{row.folder} was retired before join but is still on disk; clean it now with {row.command}."
    return None


def _report(ctx: Session, folder: str, target: str, text: str) -> None:
    try:
        send_note(ctx, target, text)
    except Exception as error:
        print(f"Could not report {folder}: {one_line(error)}.", file=ctx.stderr)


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
        send_note(ctx, folder.parent.name if folder else "orc", text)
    except Exception as error:
        print(f"Could not send the NOTE about {fault.folder}: {one_line(error)}.", file=ctx.stderr)


def _log_check_fault(ctx: Session, records: Path | None) -> bool:
    try:
        append_unless_logged(ctx.ports.files, ctx.ports.clock, fault_log_path(ctx.HOME), tool="ccdan",
                             version=dan_version(), reason="dirty-folders-check",
                             folder=str(records if records is not None else ctx.SWT), minutes_lost=0, stderr=ctx.stderr)
    except Exception:
        return False
    return True


def _answer(ctx: Session, rows: tuple[DirtyFolder, ...]) -> bool:
    lines = []
    for row in rows:
        if _blocks(ctx, row):
            lines.append(_line(row, True))
        else:
            print(_line(row, False), file=ctx.stderr)
    if not lines:
        return False
    lines.append("Run the clean command(s) above, then start the lead again.")
    ctx.output(pretool_deny("\n".join(lines)))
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
        print(f"Dirty-folders check could not run: {one_line(error)}. Allowing the lead start.{unlogged}",
              file=ctx.stderr)
        return False
    try:
        logged = log_unreadable_records(ctx.ports.files, ctx.ports.clock, fault_log_path(ctx.HOME), records, scan,
                                        stderr=ctx.stderr)
    except Exception as error:
        print(f"Could not log the unreadable work order records: {one_line(error)}.", file=ctx.stderr)
        logged = ()
    for fault in logged:
        _send_note(ctx, scan.rows, fault)
    notices = {(row.folder, row.state): notice for row in scan.rows if (notice := _notice(row))}
    for (folder, _), (target, text) in notices.items():
        _report(ctx, folder, target, text)
    return _answer(ctx, scan.rows)

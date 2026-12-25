import re

from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_kind import wuji_kind
from dan.hooks.zone_guard.wuji_record_refusal import wuji_record_refusal


def _names_request_docs(ctx, line: str, cwd: str | None, docs: bool) -> bool:
    prefix = "interface" if docs else "(?:spec|interface)"
    if cwd is None or not re.search(r"(?:^|[\s/'\"<>|;&()=])" + prefix, line):
        return False
    root = worktree_root(ctx, cwd)
    record = wuji_kind(ctx, root) if root is not None else None
    return isinstance(record, tuple) and record[0] == "request"


def _names_workshop_entry(ctx, line: str) -> bool:
    raw = manifest_table(ctx).get("workshop_files")
    if not isinstance(raw, list):
        return False
    entries = (str(x).strip().strip("/").casefold() for x in raw)
    return any(entry and entry in line for entry in entries)


def unreadable_staff_line(ctx, cmd: str, cwd: str | None) -> str | None:
    if cwd is not None and (why := wuji_record_refusal(ctx, cwd)):
        return f"the guard could not read this command line, run in {why}"
    if designer_seat(ctx):
        return None
    line = cmd.casefold()
    docs = docs_seat(ctx)
    if _names_request_docs(ctx, line, cwd, docs):
        return ("the guard could not read this command line and it names a protected request file; "
                "send the change to the designer (the docs seat writes SPEC files only)")
    if not docs and _names_workshop_entry(ctx, line):
        return "the guard could not read this command line and it names a workshop file; send the change to the designer"
    return None

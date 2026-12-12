import re

from zone_guard.designer_seat import designer_seat
from zone_guard.docs_seat import docs_seat
from zone_guard.manifest_table import manifest_table
from zone_guard.worktree_root import worktree_root
from zone_guard.wuji_kind import wuji_kind


def _names_request_docs(line: str, cwd: str | None, docs: bool) -> bool:
    prefix = "interface" if docs else "(?:spec|interface)"
    if cwd is None or not re.search(r"(?:^|[\s/'\"<>|;&()=])" + prefix, line):
        return False
    root = worktree_root(cwd)
    return root is not None and (wuji_kind(root) or ("",))[0] == "request"


def _names_workshop_entry(line: str) -> bool:
    raw = manifest_table().get("workshop_files")
    if not isinstance(raw, list):
        return False
    entries = (str(x).strip().strip("/").casefold() for x in raw)
    return any(entry and entry in line for entry in entries)


def unreadable_staff_line(cmd: str, cwd: str | None) -> str | None:
    if designer_seat():
        return None
    line = cmd.casefold()
    docs = docs_seat()
    if _names_request_docs(line, cwd, docs):
        return ("the guard could not read this command line and it names a protected request file; "
                "send the change to the designer (the docs seat writes SPEC files only)")
    if not docs and _names_workshop_entry(line):
        return "the guard could not read this command line and it names a workshop file; send the change to the designer"
    return None

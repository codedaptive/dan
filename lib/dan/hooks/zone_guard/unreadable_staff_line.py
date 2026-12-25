import re

from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_kind import wuji_kind
from dan.paths.patterns import path_matches


def _names_request_docs(ctx, line: str, cwd: str | None, docs: bool) -> bool:
    prefix = "interface" if docs else "(?:spec|interface)"
    if cwd is None or not re.search(r"(?:^|[\s/'\"<>|;&()=])" + prefix, line):
        return False
    root = worktree_root(ctx, cwd)
    return root is not None and (wuji_kind(ctx, root) or ("",))[0] == "request"


def _names_entry(line: str, entry: str) -> bool:
    cut = next((i for i, char in enumerate(entry) if char in GLOB_CHARS), None)
    if cut is None:
        return entry in line
    prefix = entry[:cut].rpartition("/")[0].strip("/")
    if prefix and prefix in line:
        return True
    for word in re.split(r"[\s'\"<>|;&()=`]+", line):
        while word:
            if path_matches(word, entry):
                return True
            word = word.partition("/")[2]
    return False


def _names_workshop_entry(ctx, line: str) -> bool:
    raw = manifest_table(ctx).get("workshop_files")
    if not isinstance(raw, list):
        return False
    entries = (str(x).strip().strip("/").casefold() for x in raw)
    return any(entry and _names_entry(line, entry) for entry in entries)


def unreadable_staff_line(ctx, cmd: str, cwd: str | None) -> str | None:
    if designer_seat(ctx):
        return None
    line = cmd.casefold()
    docs = docs_seat(ctx)
    if _names_request_docs(ctx, line, cwd, docs):
        return ("the guard could not read this command line and it names a protected request file; "
                "the docs seat writes SPEC files from what landed; put nothing about it in your hand-back; "
                "there are no hand-written INTERFACE files")
    if not docs and _names_workshop_entry(ctx, line):
        return "the guard could not read this command line and it names a workshop file; send the change to the designer"
    return None

"""build_procs: the build processes working in one worktree."""
import re

from .tool import TOOL as _TOOL

_PROG = r"(?:\S*/)?(?:ccting\s+(?:serve|builder)|git\s+fsmonitor--daemon|cargo(?:\s+watch|-watch))(?!\S)"
_SERVER = re.compile(rf"^{_PROG}|^(?:\S*/)?disclaimer(?:\s+-\S+)*\s+--\s+{_PROG}")


def build_procs(ps: dict, worktree: str) -> list[dict]:
    """Tool processes in or below the worktree, or naming its whole path in their args, other than a server form."""
    path = str(worktree)
    found = re.compile(r"(?<![\w./-])" + re.escape(path) + r"(?=[/\s]|$)")
    result = []
    for pid, p in ps.items():
        args = p["args"]
        cwd = p.get("cwd") or ""
        in_tree = cwd == path or cwd.startswith(path + "/")
        if (in_tree or (path in args and found.search(args))) and _TOOL.search(args) and not _SERVER.search(args):
            result.append({"pid": pid, **p})
    return result

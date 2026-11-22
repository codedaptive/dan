import os
from pathlib import Path

from zone_guard.classify import classify
from zone_guard.config import ORC_ZONE, PKG_ROUTE
from zone_guard.deny import deny
from zone_guard.protected import protected
from zone_guard.resolve import resolve
from zone_guard.worktree_root import worktree_root

# The flags that move where a manager starts looking for its project (npm --prefix, pnpm --dir and -C, yarn and bun --cwd).
_START_FLAGS = ("--dir", "-C", "--prefix", "--cwd")
# What makes a folder a project root. Only these: a node_modules folder or a config file (bunfig.toml, .yarnrc.yml)
# would stop this walk inside the walls while pnpm, yarn and bun walk on to a package.json outside them.
_ROOT_MARKERS = ("package.json", "pnpm-workspace.yaml")
_GLOBAL_FLAGS = ("-g", "--global")   # bare, or with any value but false (npm reads --global=true, pnpm -g=true)
_ALLOWED_FORM = "run it from a project inside your walls, or point `--dir` (npm: `--prefix`; yarn, bun: `--cwd`) at one"


def _start(words, cwd):
    """(the folder the manager starts from, its sub-command); the folder is None when it cannot be known."""
    start, sub, skip = os.path.realpath(cwd) if cwd else None, "", False
    for w in words[1:]:
        flag, eq, value = w.partition("=")
        if skip:
            start, skip = _value_of(w, cwd), False
        elif w in _START_FLAGS:
            skip = True
        elif eq and flag in _START_FLAGS:
            start = _value_of(value, cwd)
        elif not sub and not w.startswith("-"):
            sub = w
    return start, sub


def _is_global(words):
    """-g or --global (bare or with any value but false), --location=global, or the word `global` anywhere before
    a bare `--` (yarn global add, even after a flag's value; --location global). A package named `global` is
    refused too: the safe side."""
    args = words[1:words.index("--")] if "--" in words else words[1:]
    return any(w in ("--location=global", "global") or (w.partition("=")[0] in _GLOBAL_FLAGS
                                                         and w.partition("=")[2] != "false") for w in args)


def _value_of(value, cwd):
    return None if not cwd or "$" in value or "`" in value else resolve(value, cwd)


def _project_root(start):
    for folder in (start, *map(str, Path(start).parents)):
        if any(os.path.exists(os.path.join(folder, m)) for m in _ROOT_MARKERS):
            return folder
    return None


def check_package_manager(words, cwd):
    """Refuses a package manager that is a global install, or whose project root is not found, cannot be known, or is
    outside the session's walls (the orchestrator: not in a git worktree under PROTECTED): an install there
    would reach outside them."""
    start, sub = _start(words, cwd)
    what = " ".join(filter(None, (os.path.basename(words[0]), sub)))
    if start is None:
        deny(PKG_ROUTE + f"`{what}`: the folder it would run in is unknown (no working folder, or `$`/backtick "
             f"in its folder flag); {_ALLOWED_FORM}")
    if _is_global(words):
        deny(PKG_ROUTE + f"`{what}` is a global install, outside any project; {_ALLOWED_FORM}")
    root = _project_root(start)
    if root is None:
        deny(PKG_ROUTE + f"`{what}` finds no project root (no package.json or pnpm-workspace.yaml walking up from "
             f"`{start}`), so it would run with none or a global one; {_ALLOWED_FORM}")
    inside = protected(root) and worktree_root(root) is not None if ORC_ZONE else classify(root) == "zone"
    if not inside:
        where = "outside any repository" if ORC_ZONE else "outside your walls"
        deny(PKG_ROUTE + f"`{what}` would resolve the project root `{root}` (nearest package.json or "
             f"pnpm-workspace.yaml walking up from `{start}`), which is {where}; {_ALLOWED_FORM}")

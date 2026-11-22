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
# What makes a folder a project root: the managers' own markers, and node_modules, since npm's prefix rule counts one.
_ROOT_MARKERS = ("package.json", "pnpm-workspace.yaml", "bunfig.toml", ".yarnrc.yml", "node_modules")
_GLOBAL = ("-g", "--global", "--location=global")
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


def _value_of(value, cwd):
    return None if not cwd or "$" in value or "`" in value else resolve(value, cwd)


def _project_root(start):
    for folder in (start, *map(str, Path(start).parents)):
        if any(os.path.exists(os.path.join(folder, m)) for m in _ROOT_MARKERS):
            return folder
    return None


def check_package_manager(words, cwd):
    """Refuses a package manager whose project root is outside the session's walls (the orchestrator: outside any
    git worktree under PROTECTED), or cannot be known: an install there runs outside the repo."""
    start, sub = _start(words, cwd)
    what = " ".join(filter(None, (os.path.basename(words[0]), sub)))
    if start is None:
        deny(PKG_ROUTE + f"`{what}`: the folder it would run in is unknown (no working folder, or `$`/backtick "
             f"in its folder flag); {_ALLOWED_FORM}")
    if any(w in _GLOBAL for w in words[1:]):
        deny(PKG_ROUTE + f"`{what}` with a global flag installs outside any project; {_ALLOWED_FORM}")
    root = _project_root(start)
    if root is None:
        deny(PKG_ROUTE + f"`{what}` finds no project root (no package.json/workspace file walking up from "
             f"`{start}`), so it would run with none or a global one; {_ALLOWED_FORM}")
    inside = protected(root) and worktree_root(root) is not None if ORC_ZONE else classify(root) == "zone"
    if not inside:
        where = "outside any repository" if ORC_ZONE else "outside your walls"
        deny(PKG_ROUTE + f"`{what}` would resolve the project root `{root}` (nearest package.json/workspace file "
             f"walking up from `{start}`), which is {where}; {_ALLOWED_FORM}")

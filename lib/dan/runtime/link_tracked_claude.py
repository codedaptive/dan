from collections.abc import Iterable
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.session import WorktreePorts

from .link_excluded import link_excluded

MARK = "team links in a tracked .claude"


def link_tracked_claude(
    ports: WorktreePorts, tree: Path, claude_home: Path, entries: Iterable[str], memory_dir: Path
) -> tuple[list[str], list[str], list[str]] | None:
    """Link the team's entries and agent-memory by name into a .claude the tree's git tracks, hidden from git status.
    Returns (linked, kept, refused) names, kept being those something else already holds; None when git tracks
    nothing under .claude."""
    files = ports.files
    try:
        tracked = ports.proc.run(["git", "-C", str(tree), "ls-files", "--", ".claude"], stdin=None)
    except (OSError, ProcessError):
        return None
    if tracked.returncode != 0 or not tracked.stdout.strip():
        return None
    sources = {e: claude_home / e for e in entries if files.exists(claude_home / e)}
    sources["agent-memory"] = memory_dir
    free, kept = {}, []
    for name, source in sources.items():
        path = Path(tree) / ".claude" / name
        if files.is_link(path):
            if Path(files.link_target(path)) != source:
                kept.append(name)
        elif files.exists(path):
            kept.append(name)
        else:
            free[name] = source
    if not free:
        return [], kept, []
    try:
        linked, refused = link_excluded(ports, tree, ".claude", MARK, free, free)
    except (OSError, ProcessError):
        return [], kept, list(free)
    return linked, kept, refused

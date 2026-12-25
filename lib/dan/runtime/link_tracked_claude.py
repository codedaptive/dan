from collections.abc import Iterable
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.session import WorktreePorts

from .link_excluded import link_excluded

MARK = "team links in a tracked .claude"


def _held(files, path: Path, source: Path) -> bool:
    if files.is_link(path):
        return Path(files.link_target(path)) != source
    return files.exists(path)


def link_tracked_claude(
    ports: WorktreePorts, tree: Path, claude_home: Path, entries: Iterable[str], memory_dir: Path
) -> tuple[list[str], list[str], list[str]] | None:
    """Link the team's entries and agent-memory by name into a .claude the tree's git tracks, hidden from git status.
    When something else holds settings.json, the team's settings go in as settings.local.json instead. Returns
    (linked, kept, refused) names, kept being those something else already holds; None when git tracks nothing under
    .claude."""
    files = ports.files
    try:
        tracked = ports.proc.run(["git", "-C", str(tree), "ls-files", "--", ".claude"], stdin=None)
    except (OSError, ProcessError):
        return None
    if tracked.returncode != 0 or not tracked.stdout.strip():
        return None
    sources = {e: claude_home / e for e in entries if files.exists(claude_home / e)}
    sources["agent-memory"] = memory_dir
    claude = Path(tree) / ".claude"
    if "settings.json" in sources and _held(files, claude / "settings.json", sources["settings.json"]):
        sources["settings.local.json"] = sources.pop("settings.json")
    free, kept = {}, []
    for name, source in sources.items():
        path = claude / name
        if _held(files, path, source):
            kept.append(name)
        elif not files.is_link(path):
            free[name] = source
    if not free:
        return [], kept, []
    try:
        linked, refused = link_excluded(ports, tree, ".claude", MARK, free, free)
    except (OSError, ProcessError):
        return [], kept, list(free)
    return linked, kept, refused

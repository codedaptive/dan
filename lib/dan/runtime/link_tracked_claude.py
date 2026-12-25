from collections.abc import Iterable
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.files import record_text
from dan.ports.session import WorktreePorts

from .link_excluded import link_excluded

MARK = "team links in a tracked .claude"


def _held(files, path: Path, source: Path, tracked: set[str]) -> bool:
    if files.is_link(path):
        return path.name in tracked and Path(files.link_target(path)) != source
    return files.exists(path)


def link_tracked_claude(
    ports: WorktreePorts, tree: Path, claude_home: Path, entries: Iterable[str], memory_dir: Path
) -> tuple[list[str], list[str], list[str]] | None:
    """Link the team's entries and agent-memory by name into a .claude the tree's git tracks, hidden from git status.
    A name is held by a real file or folder, or by a link git tracks to another target; an untracked link to another
    target is replaced. When settings.json is held, the team's settings go in as settings.local.json instead. Returns
    (linked, kept, refused) names, kept being the held ones; None when git lists nothing under .claude."""
    files = ports.files
    try:
        listed = ports.proc.run(["git", "-C", str(tree), "ls-files", "--", ".claude"], stdin=None)
    except (OSError, ProcessError):
        return None
    if listed.returncode != 0 or not listed.stdout.strip():
        return None
    tracked = {part for line in record_text(listed.stdout, "replace").splitlines() for part in Path(line).parts[1:2]}
    sources = {e: claude_home / e for e in entries if files.exists(claude_home / e)}
    sources["agent-memory"] = memory_dir
    claude = Path(tree) / ".claude"
    if "settings.json" in sources and _held(files, claude / "settings.json", sources["settings.json"], tracked):
        sources["settings.local.json"] = sources.pop("settings.json")
    free, kept = {}, []
    for name, source in sources.items():
        path = claude / name
        if _held(files, path, source, tracked):
            kept.append(name)
        elif not files.is_link(path) or Path(files.link_target(path)) != source:
            free[name] = source
    if not free:
        return [], kept, []
    linked, refused = link_excluded(ports, tree, ".claude", MARK, free, free)
    return linked, kept, refused

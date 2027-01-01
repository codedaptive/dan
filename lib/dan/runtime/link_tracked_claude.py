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


def _listed(ports: WorktreePorts, tree: Path, recover: bool) -> list[str] | None:
    dot_git = Path(tree) / ".git"
    if recover and not ports.files.exists(dot_git) and not ports.files.is_link(dot_git):
        return []
    try:
        listed = ports.proc.run(["git", "-C", str(tree), "ls-files", "--", ".claude"], stdin=None)
    except (OSError, ProcessError):
        return None
    if listed.returncode != 0:
        return None
    return record_text(listed.stdout, "replace").splitlines()


def _sources(
    files, claude: Path, claude_home: Path, entries: Iterable[str], memory_dir: Path, tracked: set[str], shared: bool
) -> dict[str, Path]:
    sources = {e: claude_home / e for e in entries if files.exists(claude_home / e)}
    sources["agent-memory"] = memory_dir
    settings = claude / "settings.json"
    if shared and "settings.json" in sources and _held(files, settings, sources["settings.json"], tracked):
        sources["settings.local.json"] = sources.pop("settings.json")
    return sources


def _split(files, claude: Path, sources: dict[str, Path], tracked: set[str]) -> tuple[dict[str, Path], list[str]]:
    free, kept = {}, []
    for name, source in sources.items():
        path = claude / name
        if _held(files, path, source, tracked):
            kept.append(name)
        elif not files.is_link(path) or Path(files.link_target(path)) != source:
            free[name] = source
    return free, kept


def _ignored(ports: WorktreePorts, tree: Path, path: str) -> bool:
    try:
        check = ports.proc.run(["git", "-C", str(tree), "check-ignore", "-q", "--", path], stdin=None)
    except (OSError, ProcessError):
        return False
    return check.returncode == 0


def _link_missing(ports: WorktreePorts, tree: Path, sources: dict[str, Path], tracked: set[str]) -> list[str]:
    files = ports.files
    claude = Path(tree) / ".claude"
    free = {
        name: source
        for name, source in sources.items()
        if name not in tracked
        and not files.is_link(claude / name)
        and not files.exists(claude / name)
        and _ignored(ports, tree, f".claude/{name}")
    }
    if free:
        files.ensure_folder(claude)
    for name, source in free.items():
        files.symlink(claude / name, source)
    return list(free)


def link_tracked_claude(
    ports: WorktreePorts, tree: Path, claude_home: Path, entries: Iterable[str], memory_dir: Path,
    *, recover: bool = False, shared: bool = True,
) -> tuple[list[str], list[str], list[str]] | None:
    """Link the team's entries and agent-memory by name into a .claude the tree's git tracks, hidden from git status.
    A name is held by a real file or folder, or by a link git tracks to another target; an untracked link to another
    target is replaced. When settings.json is held in a shared .claude, one codeteam did not make, the team's settings
    go in as settings.local.json instead. Returns (linked, kept, refused) names, kept being the held ones; None when
    git lists nothing under .claude.

    With recover, only missing names git already ignores are linked: nothing is removed or excluded, tracked names are
    left missing, and kept and refused are empty. A tree without .git lists nothing; when git cannot list, or tracks
    .claude itself, nothing is linked."""
    files = ports.files
    listed = _listed(ports, tree, recover)
    if recover and (listed is None or ".claude" in listed):
        return [], [], []
    if not listed:
        return None
    tracked = {part for line in listed for part in Path(line).parts[1:2]}
    claude = Path(tree) / ".claude"
    sources = _sources(files, claude, claude_home, entries, memory_dir, tracked, shared)
    if recover:
        return _link_missing(ports, tree, sources, tracked), [], []
    free, kept = _split(files, claude, sources, tracked)
    if not free:
        return [], kept, []
    linked, refused = link_excluded(ports, tree, ".claude", MARK, free, free)
    return linked, kept, refused

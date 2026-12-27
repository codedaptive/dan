"""The refusal of a write to a workshop file: a path under or destructively above an entry of the manifest's top-level workshop_files (SPEC
v5.5 §23). Every floor seat is refused it, whatever orchestrator_owns or lane_shared say; only the designer's own
session (designer_seat) and the docs seat (docs_seat, §23 step 2), and their subagents with the same environment,
write there. No key, nothing is refused. Outside the live checkout, a path whose enclosing worktrees all belong
to other repositories is not a workshop file. An unknown repository or a removal containing a nested worktree
keeps the path match.
"""
from pathlib import Path

from dan.paths.patterns import path_matches
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.other_repository import other_repository
from dan.hooks.zone_guard.repo_rel import repo_rel


def _matches(rel: str, entry: str) -> bool:
    return path_matches(rel, entry) or path_matches(rel.casefold(), entry.casefold())


def _glob_below(files, root: Path, rel: str, patterns: list[str]) -> bool:
    try:
        if not patterns or not files.is_dir(root):
            return False
        pending = [root]
        while pending:
            folder = pending.pop()
            if files.is_link(folder):
                continue
            for name in files.list_folder(folder):
                child = folder / name
                if files.is_dir(child):
                    pending.append(child)
                    continue
                path = (Path(rel) / child.relative_to(root)).as_posix()
                if any(_matches(path, pattern) for pattern in patterns):
                    return True
    except OSError:
        return True
    return False


def _protected(files, path: Path, rel: str, entries: list[str], destructive: bool) -> bool:
    if any(_matches(rel, entry) for entry in entries):
        return True
    if not destructive or not entries:
        return False
    if not rel and any(files.exists(path / e) for e in ['.git', *entries]):
        return True
    if any(_matches(entry, rel) for entry in entries):
        return True
    return _glob_below(files, path, rel, [e for e in entries if not GLOB_CHARS.isdisjoint(e)])


def workshop_refusal(ctx, p: str, destructive: bool = False) -> str | None:
    """The one-line refusal naming p and the designer when p (a resolved absolute path) is, or with destructive
    contains, a workshop file and this session is neither the designer's nor the docs seat, else None. Entries are
    normalised as lane_walls normalises orchestrator_owns and matched as Walls.orchestrator_owned matches, case exact or
    both sides case-folded. For destructive folder targets, glob entries also match files below the target.
    The search skips linked folders and treats a read error as a match. Outside the live checkout, a path whose
    enclosing worktrees all belong to other repositories is not a workshop file. An unknown repository or a removal
    containing a nested worktree keeps the path match. Seats are checked only on a match."""
    rel = repo_rel(ctx, p)
    if rel is None:
        return None
    raw = manifest_table(ctx).get("workshop_files")
    entries = [e for e in (str(x).strip().strip("/") for x in raw) if e] if isinstance(raw, list) else []
    if not _protected(ctx.ports.files, Path(p), rel, entries, destructive):
        return None
    if other_repository(ctx, p, destructive=destructive):
        return None
    if designer_seat(ctx) or docs_seat(ctx):
        return None
    return (f"`{p}` is a workshop file (the manifest's workshop_files): only the designer writes it; "
            f"send the change to the designer")

from collections.abc import Iterator
from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.classify import classify
from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.model.errors import GitError


def _under(rel: str, folder: str) -> bool:
    return not folder or rel.casefold().startswith(folder.casefold() + "/")


def _could_hold(ctx: Session, folder: str) -> bool:
    return any(_under(entry, folder) or not GLOB_CHARS.isdisjoint(entry) for entry in lane_rule(ctx).orchestrator_owns)


def _entries(ctx: Session, top: Path, folder: str, *, files_only: bool) -> Iterator[str]:
    for where, dirs, names in ctx.ports.files.walk(top / folder):
        if ".git" in dirs:
            dirs.remove(".git")
        for name in names if files_only else (*dirs, *names):
            if not files_only or name != ".git":
                yield str(Path(where, name).relative_to(top))


def _on_disk(ctx: Session, top: Path, folder: str) -> bool:
    rule = lane_rule(ctx)
    if any(_under(entry, folder) and ctx.lexists(top / entry) for entry in rule.orchestrator_owns):
        return True
    if all(GLOB_CHARS.isdisjoint(entry) for entry in rule.orchestrator_owns):
        return False
    return any(rule.orchestrator_owned(rel) for rel in _entries(ctx, top, folder, files_only=False))


def _would_stage(ctx: Session, top: Path, folder: str, excludes: tuple[Path, ...], force: bool) -> bool:
    excluded = tuple(path.relative_to(top) for path in excludes if path.is_relative_to(top))
    rule = lane_rule(ctx)

    def selected(rel: str) -> bool:
        return (_under(rel, folder) and rule.orchestrator_owned(rel)
                and not any(Path(rel).is_relative_to(path) for path in excluded))

    try:
        changed = ctx.ports.guarded.status(str(top), untracked="all")
        if any(code[1] != " " and selected(rel) for rel, code in changed.items()):
            return True
        return force and any(selected(rel) and ctx.ports.guarded.ignored(str(top), rel)
                             for rel in _entries(ctx, top, folder, files_only=True))
    except GitError:
        return True


def _tracked(ctx: Session, top: Path, folder: str) -> bool:
    try:
        tracked = ctx.ports.guarded.files(str(top))
    except GitError:
        return True
    return any(_under(rel, folder) and lane_rule(ctx).orchestrator_owned(rel) for rel in tracked)


def holds_orchestrator_path(ctx: Session, path: str, *, staging: bool,
                            excludes: tuple[Path, ...] = (), force: bool = False) -> bool:
    """True when the resolved folder holds an orchestrator-owned path the git command would act on.
    Staging counts modified, deleted or untracked paths, plus ignored files with force, minus exclusions.
    Otherwise count paths on disk or tracked. Where git cannot say, the folder counts as holding one.
    A path classify does not call "zone" never holds one."""
    top, folder = worktree_root(ctx, path), repo_rel(ctx, path)
    if top is None or folder is None or not _could_hold(ctx, folder) or classify(ctx, path) != "zone":
        return False
    if staging:
        return _would_stage(ctx, top, folder, excludes, force)
    return _on_disk(ctx, top, folder) or _tracked(ctx, top, folder)

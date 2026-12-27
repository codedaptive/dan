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


def _on_disk(ctx: Session, top: Path, folder: str) -> bool:
    rule = lane_rule(ctx)
    if any(_under(entry, folder) and ctx.lexists(top / entry) for entry in rule.orchestrator_owns):
        return True
    if all(GLOB_CHARS.isdisjoint(entry) for entry in rule.orchestrator_owns):
        return False
    for where, dirs, names in ctx.ports.files.walk(top / folder):
        if ".git" in dirs:
            dirs.remove(".git")
        if any(rule.orchestrator_owned(str(Path(where, name).relative_to(top))) for name in (*dirs, *names)):
            return True
    return False


def _would_stage(ctx: Session, top: Path, folder: str, excludes: tuple[Path, ...]) -> bool:
    try:
        changed = ctx.ports.guarded.status(str(top), untracked="all")
    except GitError:
        return True
    excluded = tuple(path.relative_to(top) for path in excludes if path.is_relative_to(top))
    return any(code[1] != " " and _under(rel, folder) and lane_rule(ctx).orchestrator_owned(rel)
               and not any(Path(rel).is_relative_to(path) for path in excluded)
               for rel, code in changed.items())


def _tracked(ctx: Session, top: Path, folder: str) -> bool:
    try:
        tracked = ctx.ports.guarded.files(str(top))
    except GitError:
        return True
    return any(_under(rel, folder) and lane_rule(ctx).orchestrator_owned(rel) for rel in tracked)


def holds_orchestrator_path(ctx: Session, path: str, *, staging: bool,
                            excludes: tuple[Path, ...] = ()) -> bool:
    """True when the folder path (resolved) holds an orchestrator_owns path the git command would act on. Staging:
    one git add of the folder would stage (modified, deleted or untracked). Otherwise: one that exists on disk or is
    tracked. Where git cannot say, the folder counts as holding one. A path classify does not call "zone" (the
    lane's scratchpad, ledger and `.claude`, or outside its copies) never holds one."""
    top, folder = worktree_root(ctx, path), repo_rel(ctx, path)
    if top is None or folder is None or not _could_hold(ctx, folder) or classify(ctx, path) != "zone":
        return False
    if staging:
        return _would_stage(ctx, top, folder, excludes)
    return _on_disk(ctx, top, folder) or _tracked(ctx, top, folder)

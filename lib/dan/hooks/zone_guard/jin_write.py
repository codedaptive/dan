from pathlib import PurePath

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.zone_guard.jin_team import jin_team
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.hooks.zone_guard.resolve import resolve


def jin_write(ctx, path, cwd, how) -> str | None:
    """The refusal for a tool write under validation/jin/ of a worktree in a ccjin team, else None: there only ccjin
    writes the receipts (SPEC-tatertot-stage5 section 5, Guard). The folder is matched case-folded: on a
    case-insensitive disk VALIDATION/Jin/ is the same folder. The path test runs first so an ordinary write never
    reads the manifest."""
    if not path:
        return None
    p = resolve(ctx, path, cwd)
    rel = repo_rel(ctx, p)
    if rel is None or [part.casefold() for part in PurePath(rel).parts[:2]] != ["validation", "jin"] or not jin_team(ctx):
        return None
    return f"{PKG_ROUTE}{how} `{p}` refused: only ccjin writes under validation/jin/; run ccjin instead."

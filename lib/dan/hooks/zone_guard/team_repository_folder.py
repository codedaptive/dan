from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.manifest_table import cached_manifest


def team_repository_folder(ctx: Session) -> Path | str | None:
    repo = cached_manifest(ctx).get("repo")
    if isinstance(repo, str) and repo:
        return ctx.expanded(repo)
    return ctx.SWT or None

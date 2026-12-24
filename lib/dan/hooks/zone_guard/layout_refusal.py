from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.repo_layout import LAYOUT_FILE
from dan.layout.place import place
from dan.model.errors import GitError
from dan.model.layout import Layout


def layout_refusal(ctx: Session, layout: Layout, root: Path, rel: str) -> str | None:
    try:
        if ctx.ports.guarded.ignored(str(root), rel):
            return None
    except GitError as error:
        log(ctx, "skip", f"Cannot check whether git ignores {rel}: {error!r}")
        return None
    placement = place(layout, rel)
    if placement.inside:
        return None
    if placement.rule == "top":
        allowed = "the top level may hold: " + (", ".join(layout.top) or "nothing")
    elif placement.root is None:
        allowed = "no root allows files here"
    else:
        kinds = "; ".join(f"{kind}: {', '.join(globs) or 'none'}" for kind, globs in placement.allowed.items())
        allowed = f"{placement.root} may hold {kinds or 'no files'}"
    return (f"it is outside the repository's {LAYOUT_FILE} (rule {placement.rule}): {allowed}; "
            "ask the orchestrator for a new place")

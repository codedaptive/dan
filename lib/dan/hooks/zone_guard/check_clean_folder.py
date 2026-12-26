from pathlib import Path

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.tree_top import tree_top

_CLEAN_TARGETS = {"clean", "zone-clean", "tingclean"}
_CLEANED_TREES = {"wo", "zwt"}


def _own_folder(ctx, mdir: str | None) -> bool:
    if mdir is None or ctx.TEAM_ROOT is None:
        return False
    top = tree_top(Path(mdir), ctx.TEAM_ROOT, ctx.LANE)
    return top is not None and top.relative_to(ctx.TEAM_ROOT).parts[0] in _CLEANED_TREES


def check_clean_folder(ctx, targets: list[str], mdir: str | None) -> None:
    """Refuse a clean target whose make folder is not in one of the lane's request folders or its zone folder."""
    for tgt in targets:
        if tgt in _CLEAN_TARGETS and not _own_folder(ctx, mdir):
            deny(f"make target `{tgt}` in `{mdir}` (lanes clean only their own request folders, "
                 "wo/<lane>/<request>, and their zone folder, zwt/<lane>)")

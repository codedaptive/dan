from pathlib import PurePosixPath

from dan.layout.placement import Placement
from dan.model.layout import Layout


def layout_reason(layout: Layout, path: str, placement: Placement) -> str:
    if placement.output:
        return "is under an output glob; output is never committed"
    prefix = f"is outside the layout (rule {placement.rule}); "
    if placement.rule == "top":
        return prefix + f"top-level entries allowed: {', '.join(layout.top)}"
    if placement.root is None:
        roots = ", ".join(root.path for root in layout.roots)
        return prefix + f"no root covers {PurePosixPath(path).parent}; roots: {roots}"
    kinds = "; ".join(f"{kind}: {', '.join(globs)}" for kind, globs in placement.allowed.items())
    return prefix + f"{placement.root} allows {kinds}"

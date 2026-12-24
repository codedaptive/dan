from pathlib import PurePosixPath

from dan.layout.placement import Placement
from dan.model.layout import Layout


def refusal(layout: Layout, path: str, placement: Placement) -> str:
    if placement.output:
        return f"{path} is under an output glob; output is never committed"
    prefix = f"{path} is outside the layout (rule {placement.rule}); "
    if placement.rule == "top":
        return prefix + f"top-level entries allowed: {', '.join(layout.top)}"
    if placement.root is None:
        return prefix + f"no root covers {PurePosixPath(path).parent}; roots: " + ", ".join(
            root.path for root in layout.roots
        )
    return prefix + f"{placement.root} allows " + "; ".join(
        f"{kind}: {', '.join(globs)}" for kind, globs in placement.allowed.items()
    )

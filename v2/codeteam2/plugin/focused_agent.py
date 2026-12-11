import os

from .context import context
from .find import find
from .herdr_json import herdr_json


def focused_agent():
    """The herdr agent name (the pane label codeteam2 gives a session) of the focused pane."""
    ctx = context()
    p = ctx.get("pane") if isinstance(ctx.get("pane"), dict) else {}
    pane = p.get("pane_id") or os.environ.get("HERDR_PANE_ID") or find(ctx, "pane_id")
    label = p.get("label")
    if pane and not label:
        for p in herdr_json("pane", "list").get("panes", []):
            if p.get("pane_id") == pane:
                label = p.get("label")
    return label

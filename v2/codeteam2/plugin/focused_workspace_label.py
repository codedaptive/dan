import os

from .context import context
from .find import find
from .herdr_json import herdr_json


def focused_workspace_label():
    ctx = context()
    ws = ctx.get("workspace") if isinstance(ctx.get("workspace"), dict) else {}
    if ws.get("label"):
        return ws["label"]
    wid = ws.get("workspace_id") or os.environ.get("HERDR_WORKSPACE_ID") or find(ctx, "workspace_id")
    if wid:
        for w in herdr_json("workspace", "list").get("workspaces", []):
            if w.get("workspace_id") == wid:
                return w.get("label")
    return None

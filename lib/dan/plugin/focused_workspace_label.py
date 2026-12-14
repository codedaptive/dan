from .context import context
from .find import find


def focused_workspace_label(ports):
    ctx = context(ports)
    ws = ctx.get("workspace") if isinstance(ctx.get("workspace"), dict) else {}
    if ws.get("label"):
        return ws["label"]
    wid = ws.get("workspace_id") or ports.environ.get("HERDR_WORKSPACE_ID") or find(ctx, "workspace_id")
    if wid:
        for w in ports.panes.workspaces():
            if w.get("workspace_id") == wid:
                return w.get("label")
    return None

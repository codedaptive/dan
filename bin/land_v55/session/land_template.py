from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def land_template(t, folder: Path, stem: str) -> Path | None:
    """The landing role template for `stem` in `folder`: under v5.5, `<stem>-v55-scripted.md` first when the landing
    tool approves (approval_mode "scripted") and it exists, then `<stem>-v55.md` when it exists; else
    `<stem>-land.md` when it exists; None when the team does not land or none exists (the assistant caller falls
    back to `<stem>.md`; the lane caller refuses)."""
    if not host.landing(t):
        return None
    if not host.land_v55(t):
        names = [f"{stem}-land.md"]
    elif host.approval_mode(t) == "scripted":
        names = [f"{stem}-v55-scripted.md", f"{stem}-v55.md", f"{stem}-land.md"]
    else:
        names = [f"{stem}-v55.md", f"{stem}-land.md"]
    return next((folder / n for n in names if (folder / n).exists()), None)

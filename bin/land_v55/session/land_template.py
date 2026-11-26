from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def land_template(t, folder: Path, stem: str) -> Path | None:
    """The landing role template for `stem` in `folder`: `<stem>-v55.md` under v5.5 when it exists, else
    `<stem>-land.md` when it exists; None when the team does not land or neither exists (the assistant caller
    falls back to `<stem>.md`; the lane caller refuses)."""
    if not host.landing(t):
        return None
    names = [f"{stem}-v55.md", f"{stem}-land.md"] if host.land_v55(t) else [f"{stem}-land.md"]
    return next((folder / n for n in names if (folder / n).exists()), None)

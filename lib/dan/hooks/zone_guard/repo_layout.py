import errno
from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.log import log
from dan.layout.parse_layout import parse_layout
from dan.model.layout import Layout


LAYOUT_FILE = "layout.toml"


def repo_layout(ctx: Session, root: Path) -> Layout | None:
    path = root / LAYOUT_FILE
    try:
        return parse_layout(ctx.ports.files.read_text(path))
    except (OSError, ValueError) as error:
        if not isinstance(error, OSError) or error.errno != errno.ENOENT:
            log(ctx, "skip", f"Cannot read {path}: {error!r}")
        return None

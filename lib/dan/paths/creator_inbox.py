from __future__ import annotations

from pathlib import Path


def creator_inbox(home: str | Path) -> Path:
    return Path(home) / ".local/state/ccdan/creator-inbox.log"

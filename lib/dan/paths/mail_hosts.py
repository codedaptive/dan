from __future__ import annotations

from pathlib import Path

from dan.paths.state_root import state_root


def mail_hosts(home: str | Path) -> Path:
    return state_root(home) / "hosts.json"

from __future__ import annotations

from pathlib import Path


def lane_exchange(team) -> Path | None:
    return None if team.lab else team.ex_wt()

from typing import NamedTuple


class NotRecorded(NamedTuple):
    """Why a tool-check run left no row for its work order, and whether that refuses the check."""

    why: str
    refuse: bool

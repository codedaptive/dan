from __future__ import annotations

from dan.model.without_credentials import without_credentials


def heads_name(heads_remote: str | None) -> str | None:
    """The heads remote as it is shown, without credentials; None when heads are off."""
    return None if heads_remote == "none" else without_credentials(heads_remote or "origin")

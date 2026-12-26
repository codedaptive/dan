from __future__ import annotations

from dan.model.without_credentials import without_credentials
from dan.runtime.local_heads_remote import local_heads_remote


def heads_name(heads_remote: str | None) -> str | None:
    """The heads remote as it is shown, without credentials; None when heads are off or local."""
    name = (heads_remote or "").strip()
    return None if name == "none" or local_heads_remote(name) else without_credentials(name or "origin")

from __future__ import annotations

from dan.model.without_credentials import without_credentials


def heads_label(t) -> str:
    return without_credentials(getattr(t, "heads_remote", None) or "origin")

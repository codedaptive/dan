from __future__ import annotations

host: object


def docs_model(t) -> str:
    """The docs seat's model: the manifest's `[land] docs_model`, else claude-haiku-4-5 (SPEC v5.5 §26 step 2)."""
    return (t.m.get("land") or {}).get("docs_model") or "claude-haiku-4-5"

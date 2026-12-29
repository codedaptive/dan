"""The Codex binary the team's install record names."""


def codex_bin(record) -> str | None:
    """None when the record could not be read or names no Codex binary."""
    if not isinstance(record, dict):
        return None
    return ((record.get("harness_bin") or {}).get("codex") or {}).get("path")

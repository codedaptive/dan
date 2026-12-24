def named_published(zone: str | None) -> str | None:
    """Return the published zone to name, or None for a docs request or missing zone."""
    return None if zone is None or zone.startswith("docs:") else zone

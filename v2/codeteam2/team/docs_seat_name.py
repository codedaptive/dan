def docs_seat_name(m) -> str:
    """The docs seat's name: the manifest's seats docs value, else docs."""
    return (m or {}).get("seats", {}).get("docs") or "docs"

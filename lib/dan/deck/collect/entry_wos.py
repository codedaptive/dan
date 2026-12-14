"""entry_wos: a landing queue entry's work orders, or None when the entry is damaged."""


def entry_wos(entry: dict) -> list[str] | None:
    """The entry's "wos" when it is a list of strings, else None: a damaged entry, which no count includes."""
    wos = entry.get("wos")
    return wos if isinstance(wos, list) and all(isinstance(wo, str) for wo in wos) else None

def at_or_under(path: str, names) -> bool:
    return any(name == "." or path == name or path.startswith(name.rstrip("/") + "/") for name in names)

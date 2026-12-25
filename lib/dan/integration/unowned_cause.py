def unowned_cause(cause: str | None) -> str:
    if cause is None:
        return "unowned-folder"
    if cause.startswith("unowned-folder"):
        return cause
    return f"unowned-folder; {cause}"

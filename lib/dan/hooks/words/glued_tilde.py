def glued_tilde(value: str) -> str:
    return "./" + value if value.startswith("~") else value

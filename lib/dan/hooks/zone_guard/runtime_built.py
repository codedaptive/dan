def runtime_built(text: str) -> bool:
    return "$" in text or "`" in text

import re


def cargo_declares_module(text: str, name: str) -> bool:
    declaration = re.compile(
        r"\s*(?:#\[[^\]]*\]\s*)*(?:pub(?:\([^)]*\))?\s+)?mod\s+"
        + re.escape(name) + r"\s*[;{]"
    )
    return any(declaration.match(line) for line in text.splitlines())

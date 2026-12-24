import hashlib


def composition_id(pins: list[str], tree: str) -> str:
    return hashlib.sha256(("\n".join(sorted(pins)) + "\n" + tree).encode()).hexdigest()

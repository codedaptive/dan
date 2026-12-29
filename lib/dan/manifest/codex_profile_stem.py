import hashlib


def codex_profile_stem(team: str, seat: str, profile: bytes) -> str:
    return f"dan-{team}-{seat}-{hashlib.sha256(profile).hexdigest()}"

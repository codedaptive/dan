from __future__ import annotations


def env_name(key: str) -> str:
    if not key:
        raise ValueError("empty environment key")
    return key

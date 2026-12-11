"""squash_source: the source commit of a squash commit."""
from __future__ import annotations


def squash_source(parents: list[str], message: list[str]) -> str:
    """The squash's source from its parents and message lines: its `Wuji-Squash-Of:` trailer, else (a merge) its
    second parent; ValueError when it has neither."""
    source = next((line.removeprefix("Wuji-Squash-Of:").strip() for line in message
                   if line.startswith("Wuji-Squash-Of:")), None) or (parents[1] if len(parents) > 1 else None)
    if source is None:
        raise ValueError("it has no Wuji-Squash-Of trailer and is not a merge")
    return source

from typing import NamedTuple


class ReleaseResult(NamedTuple):
    outcome: str
    base: str | None
    source: str | None
    target: str | None

from typing import NamedTuple


class PublishResult(NamedTuple):
    moved: bool
    before: str
    after: str
    version: str | None

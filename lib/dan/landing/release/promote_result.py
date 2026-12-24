from typing import NamedTuple


class PromoteResult(NamedTuple):
    moved: bool
    before: str
    after: str

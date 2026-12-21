from typing import Literal, NamedTuple


class ReleaseBuild(NamedTuple):
    state: Literal["passed", "failed", "pending", "none"]
    run: str

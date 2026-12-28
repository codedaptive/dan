from typing import NamedTuple


class ConfigWrite(NamedTuple):
    path: str
    tree: bool = False
    deleting: bool = False
    suffix: tuple[int | None, str] | None = None

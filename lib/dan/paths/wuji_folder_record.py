from dataclasses import dataclass


@dataclass(frozen=True)
class WujiFolderRecord:
    kind: str
    zone: str
    work_order_paths: tuple[str, ...]
    needed_paths: tuple[str, ...]
    base: str | None = None

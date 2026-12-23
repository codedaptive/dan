from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Layout:
    @dataclass(frozen=True)
    class Root:
        path: str
        kinds: dict[str, tuple[str, ...]]

    top: tuple[str, ...]
    roots: tuple[Layout.Root, ...] = ()

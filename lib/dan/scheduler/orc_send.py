from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.paths.new_stored_names import NEW_STORED

if TYPE_CHECKING:
    from .runtime import Runtime


def orc_send(rt: Runtime) -> Callable[[str, str], object]:
    def send(recipient: str, body: str) -> object:
        return rt.store.add("general", NEW_STORED.sender, "NOTE", recipient, "orc", body)

    return send

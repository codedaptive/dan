from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from .decide_md_store import MdDecideStore
from .decide_moot_store import MootDecideStore
from .decide_store import DecideStore
from ..memory_plugin_installed import memory_plugin_installed

if TYPE_CHECKING:
    from ..session import Session
    from ..team import Team


def decide_store_for(session: Session, t: Team) -> DecideStore:
    if memory_plugin_installed(session.ports.files, Path(session.expand("~"))):
        return MootDecideStore(session.net, t.product, session.ports.moot_call, session.ports.clock)
    return MdDecideStore(session.ports.files, t.home / "ledger" / "decisions.md")

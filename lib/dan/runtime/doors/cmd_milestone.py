from __future__ import annotations

from argparse import Namespace
from typing import TYPE_CHECKING

from .decide_entry import DecideEntry
from .decide_store_for import decide_store_for
from .exit_unless_filed import exit_unless_filed

if TYPE_CHECKING:
    from ..session import Session
    from ..team import Team


def cmd_milestone(session: Session, t: Team, a: Namespace) -> None:
    entry = DecideEntry.from_timestamp(
        session.ports.clock.now(), "milestone status", t.product, t.product, " ".join(a.text)
    )
    exit_unless_filed("milestone", "milestone status", decide_store_for(session, t).file(entry))
    print(f"{entry.kind}: {entry.subject}", file=session.ports.stdout())

from __future__ import annotations

import sys
from argparse import Namespace
from typing import TYPE_CHECKING

from .decide_entry import DecideEntry
from .decide_store_for import decide_store_for

if TYPE_CHECKING:
    from ..session import Session
    from ..team import Team


def cmd_milestone(session: Session, t: Team, a: Namespace) -> None:
    entry = DecideEntry.from_timestamp(
        session.ports.clock.now(), "milestone status", t.product, t.product, " ".join(a.text)
    )
    if not decide_store_for(session, t).file(entry):
        sys.exit("codeteam milestone: the milestone status was not filed (moot did not answer)")
    print(f"{entry.kind}: {entry.subject}", file=session.ports.stdout())

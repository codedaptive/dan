from __future__ import annotations

import sys
from argparse import Namespace
from typing import TYPE_CHECKING

from .decide_entry import DecideEntry
from .decide_store_for import decide_store_for

if TYPE_CHECKING:
    from ..session import Session
    from ..team import Team


def cmd_decide(session: Session, t: Team, a: Namespace) -> None:
    if not a.subject:
        sys.exit("codeteam decide: a subject is required")
    if a.list:
        entries = decide_store_for(session, t).entries(a.subject)
        if entries is None:
            sys.exit("codeteam decide: the decisions were not read (moot did not answer)")
        for entry in entries:
            print(f"{entry.date} {entry.kind} {entry.subject}: {entry.text}", file=session.ports.stdout())
        return
    if not a.text:
        sys.exit("codeteam decide: decision text is required")
    text = " ".join(a.text)
    kind = "decision needed" if text.endswith("?") else "decided"
    entry = DecideEntry.from_timestamp(session.ports.clock.now(), kind, t.product, a.subject, text)
    if not decide_store_for(session, t).file(entry):
        sys.exit("codeteam decide: the decision was not filed (moot did not answer)")
    print(f"{kind}: {a.subject}", file=session.ports.stdout())

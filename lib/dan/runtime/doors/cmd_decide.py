from __future__ import annotations

import sys
from argparse import Namespace
from typing import TYPE_CHECKING

from dan.model.moot_failure import MootFailure
from dan.paths.program_name import program_name

from .decide_entry import DecideEntry
from .decide_store_for import decide_store_for
from .exit_unless_filed import exit_unless_filed

if TYPE_CHECKING:
    from ..session import Session
    from ..team import Team


def cmd_decide(session: Session, t: Team, a: Namespace) -> None:
    if not a.subject:
        sys.exit(f"{program_name('codeteam-decide')}: a subject is required")
    if a.list:
        entries = decide_store_for(session, t).entries(a.subject)
        if isinstance(entries, MootFailure):
            sys.exit(f"{program_name('codeteam-decide')}: the decisions were not read in full: {entries.text}")
        for entry in entries:
            print(f"{entry.date} {entry.kind} {entry.subject}: {entry.text}", file=session.ports.stdout())
        return
    if not a.text:
        sys.exit(f"{program_name('codeteam-decide')}: decision text is required")
    text = " ".join(a.text)
    kind = "decision needed" if text.endswith("?") else "decided"
    entry = DecideEntry.from_timestamp(session.ports.clock.now(), kind, t.product, a.subject, text)
    exit_unless_filed("decide", "decision", decide_store_for(session, t).file(entry), session.ports.stderr())
    print(f"{kind}: {a.subject}", file=session.ports.stdout())

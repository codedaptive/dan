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


def cmd_milestone(session: Session, t: Team, a: Namespace) -> None:
    if a.read:
        _read(session, t)
        return
    if not a.text:
        sys.exit(f"{program_name('codeteam-milestone')}: milestone status text is required")
    entry = DecideEntry.from_timestamp(
        session.ports.clock.now(), "milestone status", t.product, t.product, " ".join(a.text)
    )
    exit_unless_filed("milestone", "milestone status", decide_store_for(session, t).file(entry), session.ports.stderr())
    print(f"{entry.kind}: {entry.subject}", file=session.ports.stdout())


def _read(session: Session, t: Team) -> None:
    status = decide_store_for(session, t).milestone(t.product)
    if isinstance(status, MootFailure):
        sys.exit(f"{program_name('codeteam-milestone')}: the milestone status was not read: {status.text}")
    if status is None:
        print(f"no milestone status filed for {t.product}", file=session.ports.stdout())
        return
    print(f"{status.date} {status.kind} {status.subject}: {status.text}", file=session.ports.stdout())

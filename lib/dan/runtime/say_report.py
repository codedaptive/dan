from __future__ import annotations

import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .say import Say
    from .team import Team


def say_report(session: Say, t: Team, args) -> None:
    if args.channel != session.REPORT_CHANNEL:
        sys.exit(f"{session.REPORT_TYPE} is accepted only on the {session.REPORT_CHANNEL} channel")
    out = session.run_loop(
        [
            "say",
            str(t.manifest),
            session.REPORT_CHANNEL,
            args.sender,
            session.REPORT_TYPE,
            args.to,
            " ".join(args.text),
        ],
        env=session.ports.env,
    )
    print(out, end="", file=session.ports.stdout())

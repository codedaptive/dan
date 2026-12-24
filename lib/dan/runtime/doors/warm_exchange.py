from __future__ import annotations

from datetime import datetime
from pathlib import Path

from dan.ports.session import Session
from dan.runtime.output import Output
from dan.runtime.records import Records


def warm_exchange(session: Session, t, lane):
    """After a zone's work lands on exchange, build that zone there in the background
    (BUILD-REBUILD 2.3, 2026-10-23): `make warm-build` compiles its tests through the caches
    in the exchange worktree, so the Swift compile cache holds the newest exchange code and
    exchange's cargo-target (the folder new worktrees copy) is current before any zone needs
    them. Mechanical, no agent; output in <team>/warm-exchange.log. Never blocks the push."""
    ports = session.ports
    team = Records.load_team(session, t)
    zone = team["lanes"].get(lane, {}).get("path", "")
    if not zone or zone == "." or str(t.env.get("MOOT_SWIFT_XCODE", "")) != "1":
        return
    ex = t.ex_wt()
    if not ports.files.is_dir(Path(ex)):
        return
    env = dict(ports.env, **{k: t.expand(v) for k, v in t.env.items()}, CODETEAM_ZONE=zone,
               MAKEFILES=str(ports.checkout / "zone" / "zone.mk"), CODETEAM_HOME=str(ports.checkout))
    log = t.home / "warm-exchange.log"
    ports.files.append(log, f"\n== {datetime.fromtimestamp(ports.clock.now()).strftime('%Y-%m-%d %H:%M:%S')} {lane} ({zone})\n")
    ports.proc.spawn_detached(["nice", "-n", "10", "make", "--no-print-directory", "warm-build"], cwd=ex, env=env,
                     log=str(log))
    Output.say_line(session, f"{lane}: warming exchange ({zone}) in the background")

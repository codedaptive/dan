"""Runtime.__init__: a team's runtime with its herdr, terminals, store and transport."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.hc_core import HcCore
    from dan.ports.scheduler import SchedulerPorts
    from dan.team.team import Team


def __init__(self, team: Team, ports: SchedulerPorts, log=print, hc_core: HcCore | None = None):
    self.team = team
    self.ports = ports
    self.hc_core = hc_core
    self.clock, self.files = ports.clock, ports.files
    self.log = log
    self.herdr, self.store = ports.panes, ports.store
    self.terminals = ports.open_terminals(ports.child_env())
    self.seat_stream, self.seat_runs, self.seats_stale, self.strays_reported = None, {}, True, set()
    self.transport = ports.transport
    self.obs_at = 0.0
    self.waited = 0
    # Sessions this loop has observed at least once. A session's first tick in this process releases its
    # held mail (a loop start is a change), whether or not the state file remembers an earlier status.
    self.seen = set()

"""Runtime.__init__: a team's runtime with its herdr, terminals, store and transport."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.scheduler import SchedulerPorts
    from dan.ports.terminals import Terminals
    from dan.team.team import Team


def __init__(self, team: Team, ports: SchedulerPorts, log=print, *, terminals: Terminals):
    self.team = team
    self.ports = ports
    self.clock, self.files = ports.clock, ports.files
    self.log = log
    self.herdr, self.store = ports.panes, ports.store
    self.terminals = ports.open_terminals(ports.child_env())
    self.seat_stream, self.seat_runs, self.seats_stale, self.strays_reported = None, {}, True, set()
    self.transport = ports.transport
    self.terminals = terminals
    self.obs_at = 0.0
    self.waited = 0
    # Sessions this loop has observed at least once. A session's first tick in this process releases its
    # held mail (a loop start is a change), whether or not the state file remembers an earlier status.
    self.seen = set()
    # cli/main.py sets this to cli's for_creator (the scheduler may not import cli); an attribute, not an argument,
    # because tests patch cli.Runtime with `lambda team, log:` (test_cmd_status.py, test_cmd_restart_when_safe.py).
    self.creator_sender = None

"""Runtime.__init__: a team's runtime with its herdr, store and transport."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.scheduler import SchedulerPorts, Screen
    from dan.team.team import Team


def __init__(self, team: Team, ports: SchedulerPorts, codex_screen: Screen, log=print):
    self.team = team
    self.ports = ports
    self.codex_screen = codex_screen
    self.clock, self.files = ports.clock, ports.files
    self.log = log
    self.herdr, self.store = ports.panes, ports.store
    self.transport = ports.transport
    self.obs_at = 0.0
    self.waited = 0
    # Sessions this loop has observed at least once. A session's first tick in this process releases its
    # held mail (a loop start is a change), whether or not the state file remembers an earlier status.
    self.seen = set()
    self.creator_sender = None
    self.forward_retrier = None

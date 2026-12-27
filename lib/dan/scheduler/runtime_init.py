"""Runtime.__init__: a team's runtime with its herdr, store and transport."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING

from dan.policy.read_budget import ReadBudget

if TYPE_CHECKING:
    from dan.ports.scheduler import SchedulerPorts, Screen
    from dan.team.team import Team


def __init__(self, team: Team, ports: SchedulerPorts, codex_screen: Screen,
             seat_harness: Callable[[Mapping, str], str], log=print):
    self.team = team
    self.ports = ports
    self.codex_screen = codex_screen
    self.seat_harness = seat_harness
    self.clock, self.files = ports.clock, ports.files
    self.log = log
    self.herdr, self.store = ports.panes, ports.store
    self.transport = ports.transport
    self.obs_at = 0.0
    self.waited = 0
    self.seen = set()
    self.read_budget = ReadBudget()
    self.transcript_reads = {ReadBudget.KEY: self.read_budget}
    self.creator_sender = None
    self.forward_retrier = None

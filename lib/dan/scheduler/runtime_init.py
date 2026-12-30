"""Runtime.__init__: a team's runtime with its herdr, terminals, store and transport."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from dan.ports.hc_core import HcCore
    from dan.ports.scheduler import SchedulerPorts
    from dan.team.team import Team

    from .codex_reader import CodexReader


def __init__(self, team: Team, ports: SchedulerPorts, log=print, hc_core: HcCore | None = None,
             codex_screen: CodexReader | None = None, turn_evidence: Callable | None = None):
    self.turn_evidence = turn_evidence
    self.team = team
    self.ports = ports
    self.hc_core = hc_core
    self.codex_screen = codex_screen
    self.clock, self.files = ports.clock, ports.files
    self.log = log
    self.herdr, self.store = ports.panes, ports.store
    self.herdr_app, self.herdr_app_found = ports.herdr_app, None
    self.space_named, self.named_tabs = False, set()
    self.tab_failures, self.given_up_tabs = {}, set()
    self.space_failure, self.space_never_adopted = None, False
    self.terminals = ports.open_terminals(ports.child_env())
    self.seat_stream, self.seat_runs, self.seats_stale, self.strays_reported = None, {}, True, set()
    self.transport = ports.transport
    self.obs_at = 0.0
    self.waited = 0
    self.seen = set()

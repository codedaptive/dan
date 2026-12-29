from __future__ import annotations

from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.shared.commands import CONFLICT
from dan.ports.landing import LandingPorts


def cmd_would_merge(ports: LandingPorts, team, a):
    """Try the commit a.change resolves to onto integration in a throwaway merge and report its conflicts; integration
    never moves (SPEC v5.5 §7.3). A change that does not resolve exits 1. The lines printed name a.change as given.
    Exit 0 clean, 2 conflicted."""
    require_v55(ports, "would-merge", team)
    with jj_failures(ports, f"would-merge {a.change}"):
        commit = ports.history.resolve_revision(team.repo, a.change)[1]
        check = ports.history.would_merge(team.repo, team.integration, commit, f"would-merge check {a.change}")
    if check.clean:
        ports.emit(f"would-merge {a.change}: clean")
        return
    ports.emit(f"would-merge {a.change}: conflicted")
    for path in check.paths:
        ports.emit(f"  {path}")
    raise SystemExit(CONFLICT)

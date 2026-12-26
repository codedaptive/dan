from __future__ import annotations

import shlex
from collections.abc import Callable
from pathlib import Path

from dan.landing.checks.selected_nothing_cause import selected_nothing_cause
from dan.landing.queue.followups import step_owner
from dan.landing.reach.paths import in_scope
from dan.manifest.landing import jin2
from dan.paths.owners import longest_owners
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def g7_no_step(
    ports: LandingPorts, team: Team, folder: Path, zones: list[str], paths: list[str], steps: list[tuple[str, str]],
    steps_alone: Callable[[str], list[tuple[str, str]]],
) -> list[tuple[str, str]]:
    """A failing step for each reached zone that has none in steps and holds a test file of the kind G7 asked of it.
    steps_alone(zone) gives the zone's steps planned by itself, so a zone whose command another zone's step already
    runs is not stepless."""
    if jin2(team.m):
        return []
    built = {step_owner(team, name, ports=ports) if " (" in name else name for name, _ in steps}
    selector = team.c("rit_selector", None) if paths else None
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    changed = {zone for f in paths if not f.endswith(docs) for zone in longest_owners(team.zones, f, in_scope)}
    failing = []
    for zone in dict.fromkeys(zones):
        if zone in built:
            continue
        asked = None if zone in changed else selector
        cause = selected_nothing_cause(ports, team, folder, zone, asked)
        if cause is None or steps_alone(zone):
            continue
        reason = f"zone {zone} selected no tests, with no step built: it {cause}"
        failing.append((f"{'tests' if asked is None else 'rits'} {zone} (no step)",
                        shlex.join(("sh", "-c", f"echo {shlex.quote(reason)} >&2; exit 1"))))
    return failing

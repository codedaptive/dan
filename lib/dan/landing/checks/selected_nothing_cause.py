from __future__ import annotations

from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.selector_at_word_start import selector_at_word_start


def _names_selector(ports: LandingPorts, path: Path, selector: str) -> bool:
    try:
        return selector_at_word_start(ports.files.read_text(path, errors="replace"), selector)
    except OSError:
        return False


def selected_nothing_cause(
    ports: LandingPorts, team: Team, folder: Path, zone: str, selector: str | None = None
) -> str | None:
    tests = ports.zone_integration_tests(team, zone, ports.tree_files(team, folder))
    kind = "test"
    if selector is not None:
        kind = "RIT"
        roots = ports.rit_roots(folder, list(dict.fromkeys(str(Path(f).parent) for f in tests)), selector)
        tests = [f for f in tests if str(Path(f).parent) in roots and _names_selector(ports, folder / f, selector)]
    if not tests:
        return None
    return f"holds {kind} file {tests[0]} and selects no zone check; the zone needs a zone check for its tests"

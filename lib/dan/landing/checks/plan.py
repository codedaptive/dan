from __future__ import annotations

from functools import partial
from pathlib import Path

import dan.landing.checks.owners as checks_owners
import dan.landing.checks.slots as checks_slots
from dan.landing.checks.g7_no_step import g7_no_step
from dan.landing.landing.checks import TEST_TEMPLATE
from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.landing.zone_integration_steps import zone_integration_steps
from dan.landing.queue.plan import repo_integration_steps
from dan.landing.queue.units import lane_test_key
from dan.landing.reach.dependencies import reach_with_unplaced
from dan.landing.reach.paths import in_scope
from dan.paths.env_name import env_name
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

INTEGRATION_COMMAND = f"( export GROUP=integration {env_name('CODETEAM_TEST_GROUP')}=integration; {{}}\n)"

_CHECK_GUIDE = (
    'G7: a check step that prints "the check could not run:" names no code: hold the verdict and tell '
    "the orchestrator; otherwise give every error's <path>:<line> (not a warning's) to land-verdict fail "
    "as a --failure, wherever it falls, with the error's message line as printed after it (a compile "
    'error\'s, its code included, names the missing item) ("G7 check: fails in <folder>" lines name the '
    'reached folders the errors fall in; "G7 check: the failure names no reached folder" says none '
    "does): a failure naming a missing item goes back to each squash that removed it; otherwise the "
    "verdict sends back the squash of the zone that owns the failing code or, when that zone has no "
    "squash in the landing, each squash whose changed lines lie on its path, and when none does, files a "
    "fix-forward for the zone that owns the failing code (the orchestrator on a tie or with no owner), "
    "and that failure does not fail the landing (the batch lands through G8; on a ccwuji team only once the "
    "base run shows those failures on the base too)"
)
_PLACELESS_GUIDE = (
    "G7: give every failure that ran (a check's or a test step's, never a warning) to land-verdict "
    "fail as a --failure, starting with its <path>:<line> when it has one, then its message line as "
    "printed (a compile or import error's, its code included, names the missing item); a failure "
    "naming a missing item goes back to each squash that removed it, placed or not; any other failure "
    "that names no place lies on no squash and holds nothing: the tool files it to orc once, when the "
    "landing, or the landing that lands again, publishes, else with the send-back, the hold or the "
    "refusal; so when no failure names a place or a removed item, the base run decides: "
    "the landing lands through G8 when they fail on the base too, else the squash whose removal clears "
    "them goes back, or, when none does or the one squash lies outside their cover, the batch is held and orc "
    "told. A check that could not run "
    "is not such a failure: it holds the verdict."
)


def _placed(ports, team, folder, paths, base, unplaced):
    zones, missing = reach_with_unplaced(ports, team, folder, paths, base=base)
    if unplaced is not None:
        unplaced.extend(item for item in missing if item not in unplaced)
    return zones


def g7_test_commands(ports: LandingPorts, team: Team, folder: Path, zones: list[str],
                     paths: list[str], base: str | None = None) -> list[dict]:
    build = partial(
        ports.zone_steps, team, folder,
        in_scope=in_scope,
        zone_tests=partial(zone_integration_steps, ports, base=base),
        test_folders=partial(test_folders, ports, base=base),
        rit_roots=ports.rit_roots,
        lane_rec=lane_rec,
        lane_test_key=lane_test_key,
        zone_tool=str(ports.here / "zone-tool"),
        test_template=TEST_TEMPLATE,
    )
    tests = build(zones, paths, repo_integration_steps=(
        partial(repo_integration_steps, ports=ports) if paths else _no_repo_steps))
    stepless = g7_no_step(ports, team, folder, zones, paths, tests,
                          lambda zone: build([zone], paths, repo_integration_steps=_no_repo_steps))
    return _commands([*tests, *stepless])


def _no_repo_steps(*args, **kwargs) -> list:
    return []


def _commands(steps):
    return [{"step": name, "command": INTEGRATION_COMMAND.format(command)} for name, command in steps]


def g7_commands(ports: LandingPorts, team: Team, folder: Path, base: str, paths: list[str], *,
                unplaced: list[tuple[str, str]] | None = None) -> list[dict]:
    checks, commands = [], []
    if paths:
        step_team, step_paths = checks_owners.code_read_view(team, paths)
        zones = checks_owners.g7_owner_zones(ports, team, folder, paths)
        owned = zones is not None
        if not owned:
            zones = _placed(ports, team, folder, paths, base, unplaced)
            if step_team is not team:
                extra = _placed(ports, step_team, folder, step_paths, base, unplaced)
                zones = sorted(set(zones) | set(extra))
        checks = _check_steps(ports, team, folder, base, paths, zones, owned, unplaced)
        commands = _commands(checks) + g7_test_commands(ports, step_team, folder, zones, step_paths, base)
    if not commands:
        ports.emit("G7: no integration tests reach this landing")
        return []
    ports.emit(f"G7: run these commands in {folder}, and only these:")
    for i, step in enumerate(commands, 1):
        ports.emit(f"--- G7 step {i} of {len(commands)}: {step['step']} ---")
        ports.emit(step["command"])
        ports.emit(f"--- end of G7 step {i} ---")
    if checks:
        ports.emit(_CHECK_GUIDE)
    ports.emit(_PLACELESS_GUIDE)
    return commands


def _check_steps(
    ports: LandingPorts, team: Team, folder: Path, base: str, paths: list[str], zones: list[str], owned: bool,
    unplaced: list[tuple[str, str]] | None = None,
) -> list:
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    if owned and (code := [path for path in paths if not path.endswith(docs)]):
        zones = sorted(set(zones) | set(_placed(ports, team, folder, code, base, unplaced)))
    if team.c("check", None) == "":
        return []
    return checks_slots.g7_check_step(ports, team, folder, zones) or []

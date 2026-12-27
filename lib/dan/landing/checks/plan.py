from __future__ import annotations

from functools import partial
from pathlib import Path

import dan.landing.checks.owners as checks_owners
import dan.landing.checks.slots as checks_slots
from dan.landing.checks.g7_builder import g7_builder
from dan.landing.checks.g7_step_commands import g7_step_commands
from dan.landing.queue.plan import repo_integration_steps
from dan.landing.reach.dependencies import reach
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_CHECK_GUIDE = (
    'combined integration tests: a check step that prints "the check could not run:" names no code: hold the verdict and tell '
    "the orchestrator; otherwise give every error's <path>:<line> (not a warning's) to land-verdict fail "
    "as a --failure, wherever it falls, with the error's message line as printed after it (a compile "
    'error\'s, its code included, names the missing item) ("combined integration check: fails in <folder>" lines name the '
    'reached folders the errors fall in; "combined integration check: the failure names no reached folder" says none '
    "does): a failure naming a missing item goes back to each squash that removed it; otherwise the "
    "verdict sends back the squash of the zone that owns the failing code or, when that zone has no "
    "squash in the landing, each squash whose changed lines lie on its path, and when none does, files a "
    "fix-forward for the zone that owns the failing code (the orchestrator on a tie or with no owner), "
    "and that failure does not fail the landing (the batch lands through publication; on a ccwuji team only once the "
    "base run shows those failures on the base too)"
)
_PLACELESS_GUIDE = (
    "combined integration tests: give every failure that ran (a check's or a test step's, never a warning) to land-verdict "
    "fail as a --failure, starting with its <path>:<line> when it has one, then its message line as "
    "printed (a compile or import error's, its code included, names the missing item); a failure "
    "naming a missing item goes back to each squash that removed it, placed or not; any other failure "
    "that names no place lies on no squash and holds nothing: the tool files it to orc once, when the "
    "landing, or the landing that lands again, publishes, else with the send-back, the hold or the "
    "refusal; so when no failure names a place or a removed item, the base run decides: "
    "the landing lands through publication when they fail on the base too, else the squash whose removal clears "
    "them goes back, or, when none does or the one squash lies outside their cover, the batch is held and orc "
    "told. A check that could not run "
    "is not such a failure: it holds the verdict."
)


def g7_commands(ports: LandingPorts, team: Team, folder: Path, base: str, paths: list[str]) -> list[dict]:
    checks, steps = [], []
    if paths:
        step_team, step_paths = checks_owners.code_read_view(team, paths)
        zones = checks_owners.g7_owner_zones(ports, team, folder, paths)
        owned = zones is not None
        if not owned:
            zones = reach(ports, team, folder, paths, base=base)
            if step_team is not team:
                zones = sorted(set(zones) | set(reach(ports, step_team, folder, step_paths, base=base)))
        checks = _check_steps(ports, team, folder, base, paths, zones, owned)
        build = g7_builder(ports, step_team, folder)
        tests = build(zones, step_paths, repo_integration_steps=partial(repo_integration_steps, ports=ports))
        steps = g7_step_commands(
            ports, step_team, folder, zones, step_paths, tests,
            lambda zone: build([zone], step_paths, repo_integration_steps=lambda *args, **kwargs: []),
            before=checks,
        )
    if not steps:
        ports.emit("combined integration tests: none reach this landing")
        return []
    commands = [{"step": name, "command": command} for name, command in steps]
    ports.emit(f"combined integration tests: run these commands in {folder}, and only these:")
    for i, step in enumerate(commands, 1):
        ports.emit(f"--- combined integration test step {i} of {len(commands)}: {step['step']} ---")
        ports.emit(step["command"])
        ports.emit(f"--- end of combined integration test step {i} ---")
    if checks:
        ports.emit(_CHECK_GUIDE)
    ports.emit(_PLACELESS_GUIDE)
    return commands


def _check_steps(
    ports: LandingPorts, team: Team, folder: Path, base: str, paths: list[str], zones: list[str], owned: bool
) -> list:
    """g7_check_step for the team's check slot: none when [land] check is "" (as in compile_steps) or the team has
    no slot. When zones are g7_owner_zones' (owned), the slot gets them joined with reach from base over the changed
    paths that are not documents (docs_only_suffixes, as g7_owner_zones tells them): the zones holding such a path
    and every zone whose package depends on one, directly unless [land] reach is "chain" (SPEC v5.5 §8 step 2: the
    kits that touch the changed kit). Reach runs only then, and only when such a path exists; else the slot gets
    zones as they are."""
    if team.c("check", None) == "":
        return []
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    if owned and (code := [path for path in paths if not path.endswith(docs)]):
        zones = sorted(set(zones) | set(reach(ports, team, folder, code, base=base)))
    return checks_slots.g7_check_step(ports, team, folder, zones) or []

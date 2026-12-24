from __future__ import annotations

import json
from pathlib import Path

import dan.landing.checks.plan as checks_plan
import dan.landing.landing.documentation as landing_documentation
import dan.landing.landing.membership as landing_membership
from dan.landing.checks.copy_unplaced import copy_unplaced
from dan.landing.checks.unplaced_request import unplaced_request
from dan.landing.folders.index import index_root
from dan.landing.folders.index_tool import index_tool
from dan.landing.owners.paths import contract_consumers
from dan.landing.owners.tests_map import path_test_owner
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def code_read_view(team: Team, paths: list[str]) -> tuple[object, list[str]]:
    """The team and paths zone_steps gets, and whose reach g7_commands adds to team's when g7_owner_zones gives None: team and paths themselves when
    no path is a code-read document, else a _DocsAsCode view of team and paths without the plain documents, in their
    order.
    dan.integration.zone_steps, dan.integration.reach and test_folders tell documents from code by suffix alone:
    with the suffixes off, a code-read document reaches its zone's tests the way code does, and leaving the plain
    documents out of the paths keeps them reaching nothing themselves. The suffixes off also keep every tracked
    document as a naming node in dan.integration.reach._nodes, so a document that names a code-read document can
    pull in the scripts that name it: the view can reach more than code would, never less."""
    code_read = landing_documentation.code_read_docs(team, paths)
    if not code_read:
        return team, paths
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    return _DocsAsCode(team), [path for path in paths if path in code_read or not path.endswith(docs)]


class _DocsAsCode:
    """team with no docs_only_suffixes; every other config key and attribute is team's."""

    def __init__(self, team: Team) -> None:
        self._team = team

    def c(self, key: str, default: object = None) -> object:
        return [] if key == "docs_only_suffixes" else self._team.c(key, default)

    def __getattr__(self, name: str) -> object:
        return getattr(self._team, name)


def g7_steps(ports: LandingPorts, team: Team, folder: Path, rec: dict) -> None:
    """Work out the waiting landing's G7 steps in `folder` (g7_commands from rec["base"]) and keep them in rec under
    "g7". G7 runs over rec["changed"] less the files that only members labelled no_build (comment-only) changed, so
    a file a built member also changed stays."""
    members = landing_membership.landing_members(rec)
    tested = {path for member in members if "no_build" not in member for path in member["changed"]}
    comment_only = {path for member in members if "no_build" in member for path in member["changed"]} - tested
    unplaced = []
    rec["g7"] = checks_plan.g7_commands(
        ports, team, folder, rec["base"], [path for path in rec["changed"] if path not in comment_only],
        unplaced=unplaced,
    )
    if unplaced:
        unplaced_request(ports, team, folder, rec, unplaced)
    else:
        copy_unplaced({}, rec)


def g7_owner_zones(ports: LandingPorts, team: Team, folder: Path, paths: list[str]) -> list[str] | None:
    """Return owners of changed and affected tests plus contract consumers, or None for path reach."""
    if not team.c("test_owners", None) or landing_documentation.code_read_docs(team, paths):
        return None
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code = [path for path in paths if not path.endswith(docs)]
    tests = [path for path in paths if is_test_file(path, team.c("test_globs", []))]
    if code:
        if (affected := _affected(ports, team, folder, code)) is None:
            return None
        tests += affected
    owners = set().union(*(_owners(ports, team, test) for test in tests))
    if not owners <= set(team.zones):
        return None
    return sorted(owners | contract_consumers(team, paths))


def _owners(ports: LandingPorts, team: Team, test: str) -> set[str | None]:
    """The zones the map gives the test at path test: path_test_owner's answer, or on a tie ("orc") each zone whose
    own list names it, asked of a view of team with that one zone so mapped_test_owner stays the map's one reader."""
    owner = path_test_owner(ports, team, test)
    if owner != "orc":
        return {owner}
    return {zone for zone in team.zones if path_test_owner(ports, _OneZone(team, zone), test) == zone}


class _OneZone:
    """team with zones cut to zone alone; every other attribute, c() included, is team's."""

    def __init__(self, team: Team, zone: str) -> None:
        self._team = team
        self.zones = {zone: team.zones[zone]}

    def __getattr__(self, name: str) -> object:
        return getattr(self._team, name)


def _affected(ports: LandingPorts, team: Team, folder: Path, code: list[str]) -> list[str] | None:
    tool, label, why = index_tool(ports, folder, ting_folder=True)
    root = folder
    if label != "ccting":
        tool = ports.graph
        root = _codegraph_root(ports, team, folder, code, why)
        if root is None:
            return None
    try:
        r = ports.run_tool([tool, "affected", "-p", str(root), "-j", *code])
        answer = json.loads(r.stdout)
    except (OSError, ValueError):
        return None
    tests = answer.get("affectedTests") if r.returncode == 0 and isinstance(answer, dict) else None
    if not isinstance(tests, list) or not all(isinstance(test, str) for test in tests):
        return None
    return tests


def _codegraph_root(
    ports: LandingPorts, team: Team, folder: Path, code: list[str], why: str | None
) -> Path | None:
    root = index_root(ports, team, folder)
    if not ports.files.exists(root / ".codegraph" / "codegraph.db"):
        if why != "ccting not installed":
            why = f"no CodeGraph index in {root}"
        ports.emit(f"G7 test owners: {why}, zones by path reach")
        return None
    if not ports.which(ports.graph):
        ports.emit("G7 test owners: codegraph not installed, zones by path reach")
        return None
    if root != folder and not all(ports.files.exists(root / path) for path in code):
        return None
    return root

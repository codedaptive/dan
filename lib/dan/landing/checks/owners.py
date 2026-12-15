from __future__ import annotations

import json
from pathlib import Path

import dan.landing.checks.plan as checks_plan
import dan.landing.landing.documentation as landing_documentation
import dan.landing.landing.membership as landing_membership
from dan.landing.folders.index import index_root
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
    a file a built member also changed stays. When G7 runs ccjin, rec["g7_no_checks"] gets the reached zones when no
    integration check covers the batch (g7_commands' no_checks, else []): its presence tells land-verdict to commit
    G7's receipts. Only rec changes; the caller saves it."""
    members = landing_membership.landing_members(rec)
    tested = {path for member in members if "no_build" not in member for path in member["changed"]}
    comment_only = {path for member in members if "no_build" in member for path in member["changed"]} - tested
    steps = checks_plan.g7_commands(
        ports, team, folder, rec["base"], [path for path in rec["changed"] if path not in comment_only]
    )
    rec["g7"] = steps
    if (no_checks := getattr(steps, "no_checks", None)) is not None:
        rec["g7_no_checks"] = no_checks


def g7_owner_zones(ports: LandingPorts, team: Team, folder: Path, paths: list[str]) -> list[str] | None:
    """The zones G7 tests for paths by the team's test owner map (S-85), or None, and the caller keeps path reach.

    The zones are the sorted owners of the tests `codegraph affected` names for the paths that are not documents
    (docs_only_suffixes) and of the changed test files among paths (is_test_file with test_globs), joined with
    contract_consumers' zones, the team's consumers of each [land.contracts] pattern a path matches: a contract file
    adds its consumers' kits (D615). A test's owners are path_test_owner's zone for its path; for a test the map lists
    under two or more zones ("orc"), every one of those zones, since a tie runs every tied zone (Orc #9730). No path
    that is code or a test: no CodeGraph call, and the contract consumers alone. None, so that every doubt runs more:
    test_owners unset or empty; a path is a code-read document (code_read_docs), whose reach g7_commands joins;
    the root index_root picks has no CodeGraph database (.codegraph/codegraph.db), or no CLI (each printing one line that says so); reading team.repo's
    index, a code path team.repo lacks; affected fails or answers in a shape other than an object with an
    "affectedTests" list of strings; or a test no zone of the team's lists."""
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
    """The test files `codegraph affected` names for code, read from index_root's index (folder's, else team.repo's);
    None without a CodeGraph database (.codegraph/codegraph.db) there or a CLI, each printing one line that says so
    and that path reach decides, when it fails or answers in another shape, or when team.repo's index is read and a
    code path is missing from team.repo, since that index cannot name the tests of a file it lacks."""
    root = index_root(ports, team, folder)
    if not ports.files.exists(root / ".codegraph" / "codegraph.db"):
        ports.emit(f"G7 test owners: no CodeGraph index in {root}, zones by path reach")
        return None
    if not ports.which(ports.graph):
        ports.emit("G7 test owners: codegraph not installed, zones by path reach")
        return None
    if root != folder and not all(ports.files.exists(root / path) for path in code):
        return None
    try:
        r = ports.run_tool([ports.graph, "affected", "-p", str(root), "-j", *code])
        answer = json.loads(r.stdout)
    except (OSError, ValueError):
        return None
    tests = answer.get("affectedTests") if r.returncode == 0 and isinstance(answer, dict) else None
    if not isinstance(tests, list) or not all(isinstance(test, str) for test in tests):
        return None
    return tests

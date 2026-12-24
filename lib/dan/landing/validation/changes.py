from __future__ import annotations

import re
from pathlib import Path

from dan.landing.reach.dependencies import reach_with_unplaced
from dan.landing.shared.commands import git
from dan.landing.validation.findings import validation_zone
from dan.landing.validation.history import last_pass
from dan.paths.moves import folder_kind
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def load_history(rows: list[dict], name: str) -> str | None:
    """The commit of the newest earlier validation run (rows oldest first) at which test `name` passed: the run lists
    it as "pass", or does not list it and passed as a whole. A skipped run (SPEC v5.5 Stage 7 step 1) validated
    nothing, and a run that could not run (error, toolchain) says nothing, so both are passed over; "load", "fail" and
    "hung" are not a pass. None when there is none (SPEC v5.5 Stage 7 step 5, creator #7311: history first)."""
    for row in reversed(rows):
        if row.get("skipped") or row.get("result") not in ("pass", "fail", "hung"):
            continue
        listed = next((test for test in row.get("tests", []) if test["name"] == name), None)
        if (listed["result"] if listed else row["result"]) == "pass":
            return row["commit"]
    return None


def changed_since(ports: LandingPorts, team: Team, P: str, C: str) -> list[str] | None:
    """The files changed from P to C in the team's repository, or None when git cannot say (SPEC v5.5 Stage 7 steps 1
    and 5, creator #7311): an unknown change is never read as no change. A rename lists both its paths (--no-renames),
    so a file renamed out of product code or out of a validation folder still counts where it was."""
    diff = git(ports, team.repo, "diff", "--name-only", "--no-renames", P, C, check=False)
    return diff.stdout.splitlines() if diff.returncode == 0 and isinstance(diff.stdout, str) else None


def touches_test(ports: LandingPorts, team: Team, tree, name: str, files: list[str]) -> bool:
    """Whether a change of `files` reaches validation test `name`, by the Stage 2 reach (SPEC v5.5 Stage 7 step 5,
    creator #7311: a load failure is one no landing since its last pass touched). Documents never count. A changed
    file that is the test counts; a folder's test ("<group> tests (<folder>)") counts exactly when reaching_tests
    selects some or all of the folder, since the folder's zone (orc) would count any change; any other test's zone
    counts when the change reaches it, and orc, whose narrower reach is unknown, is reached by any change."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    changed = [f for f in files if not f.endswith(docs)]
    if not changed:
        return False
    if name in changed:
        return True
    if folder := re.fullmatch(r"(.+) tests \((.+)\)", name):
        if ports.reaching_tests(tree, folder[2], files, docs) != []:
            return True
        locks = [f for f in changed if Path(f).name == "Cargo.lock"]
        return bool(locks and reach_with_unplaced(ports, team, tree, locks)[1])
    step = re.fullmatch(r"tests (.+) \(.+\)", name)
    zone = step[1] if step else validation_zone(ports, team, name)
    if zone == "orc":
        return True
    zones, unplaced = reach_with_unplaced(ports, team, tree, files)
    return bool(unplaced) or zone in zones


def unchanged_since_pass(ports: LandingPorts, team: Team, rows: list[dict], C: str) -> str | None:
    """The last passing validation commit P when nothing from P to C needs a validation run, else None (SPEC v5.5
    Stage 7 step 1, creator #7311: no run without product or validation-test changes). Product code is any file that
    is neither a document nor a test file; a validation test is a file in a validation folder or under the team's
    validation_tests. A document changes nothing a validation run checks; a test outside the validation folders was
    run before it landed (a zone ZUT or ZIT at its gate, a RIT at G7). None too when there is no passing run or git
    cannot say what changed. A skipped run or a pass that ran no tests validated nothing, so it is never P."""
    ran = [row for row in rows if not row.get("skipped") and (row.get("tests") or row.get("result") != "pass")]
    P = last_pass(ran, C)
    if P is None or (files := changed_since(ports, team, P, C)) is None:
        return None
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    globs = team.c("test_globs", [])
    validation = team.c("validation_tests", "tests/validation").strip("/") + "/"
    for f in files:
        if folder_kind(f) == "validation" or f.startswith(validation):
            return None
        if not f.endswith(docs) and not is_test_file(f, globs):
            return None
    return P

from __future__ import annotations

import re

from dan.landing.owners.paths import path_owner
from dan.landing.owners.tests_map import is_module_name, mapped_test_owner
from dan.landing.recheck.findings import landing_fix_note, recheck_findings
from dan.landing.review.findings import (
    FindingsLock,
    all_findings,
    load_findings,
    save_findings,
    update_finding,
)
from dan.landing.review.publications import published_zone
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def validation_zone(ports: LandingPorts, team: Team, name: str) -> str:
    """The zone a failing validation test's finding goes to: a name that is a zone; X for `tests X (Y)`, a zone's test step; the
    orchestrator for the suite, the validation folder, and the repo folder steps `validation tests (<folder>)` and
    `integration tests (<folder>)`; else the zone the [land] test_owners map names (mapped_test_owner); else the zone
    owning the test's path (path_owner), the orchestrator on a tie or when no zone owns it. A name is also read as a
    dotted Python module name (pkg.mod.test_x as pkg/mod/test_x.py) only when is_module_name says it is one (every
    dot-separated part a Python identifier, the last not a file extension); the most specific entry holding either
    form decides. Any other name (a path, check.test.ts) is read as given (Orc ruling #6998)."""
    if name in team.zones:
        return name
    if match := re.fullmatch(r"tests (.+) \(.+\)", name):
        return match[1]
    if name == "suite" or name == team.c("validation_tests", "tests/validation") or name.startswith("validation tests (") \
            or name.startswith("integration tests ("):
        return "orc"
    if zone := mapped_test_owner(ports, team, name):
        return zone
    paths = (name, name.replace(".", "/") + ".py") if is_module_name(name) else (name,)
    return path_owner(ports, team, *paths) or "orc"


def open_validation_finding(ports: LandingPorts, team: Team, C: str, test: dict, when: str, blame: dict | None = None) -> None:
    """Allocate and route one real failure while the caller holds FindingsLock; a load failure never reaches it
    (sort_failures; SPEC v5.5 Stage 7 step 5, creator #7311). Under [land] v55 a failure at a published
    commit goes to the zone whose squash made it when one squash alone published that commit (§10; published_zone);
    otherwise, a batch's commit included, to the zone the test belongs to (validation_zone:
    the test owner map's zone, else the zone owning its path, the orchestrator on a tie). A bisect's blame
    (bisect_blame) overrides both: a test it names under "at_base" (failing at the bisect's base too) goes to
    validation_zone's zone with that note and bisect record; any other test, when the blame carries a bisect answer,
    goes to the blamed zone, or to validation_zone's when the answer names several squashes and no zone. The finding's
    `what` then ends with the blame's note and it keeps the blame's bisect. The REQUEST asks
    for the fix in the zone's next squash (squash --fixes) under [land] v55, and for a work order landed with land
    --fixes otherwise."""
    items = load_findings(team, "validation", ports=ports)
    fid = f"validation#{len(items) + 1}"
    zone = (team.v55 and published_zone(ports, team, C)) or validation_zone(ports, team, test["name"])
    what = f"{test['name']} {'hangs' if test['result'] == 'hung' else 'fails'} in validation at C {C[:10]}"
    if test.get("failing"):
        what += f"; failing tests: {', '.join(test['failing'])}"
    if test.get("log"):
        what += f"; log: {test['log']}"
    items.append({"id": fid, "time": when, "by": "validation", "also": [], "feature": "validation", "wos": [],
                  "zone": zone, "where": test["name"], "severity": 2, "kind": "test", "what": what,
                  "belongs": "", "state": "open", "fixed_by": None, "closed": None, "reason": None,
                  "test": test["name"], "commits": [C]})
    if blame := _test_blame(blame, test["name"]):
        zone, what = blame.get("zone") or validation_zone(ports, team, test["name"]), what + blame["note"]
        items[-1].update(zone=zone, what=what, bisect=blame["bisect"])
    save_findings(team, "validation", items, ports=ports)
    team.notify(seat_recipient(team.m, zone), "REQUEST",
                f"FIX-FORWARD {fid} | zone {zone} | test {test['name']} | C {C[:10]} | {what}. "
                + (f"Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land "
                   f"{team.manifest} squash {zone} --fixes {fid}." if team.v55 else
                   f"Route as a work order; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}.")
                + landing_fix_note(team, C))


def _test_blame(blame: dict | None, name: str) -> dict | None:
    """The part of bisect_blame's answer for the test name: its "at_base" blame when it names the test, else the
    bisect answer when there is one (it carries a note), else none."""
    if not blame:
        return None
    if name in blame.get("at_base", {}).get("tests", ()):
        return blame["at_base"]
    return blame if "note" in blame else None


def apply_validation_findings(ports: LandingPorts, team: Team, C: str, tests: list[dict], when: str, blame: dict | None = None) -> None:
    """Open, extend and close validation findings from C's tests; blame routes the new ones (bisect_blame)."""
    with FindingsLock(team, ports=ports):
        changes = recheck_findings(tests, [fix for fix in all_findings(team, ports=ports)
                                          if fix["state"] == "open" and fix.get("by") == "validation"])
        for name in changes["open"]:
            open_validation_finding(ports, team, C, next(test for test in tests if test["name"] == name), when, blame)
        for fid in changes["add"]:
            feature = fid.rsplit("#", 1)[0]
            items = load_findings(team, feature, ports=ports)
            commits = next(item for item in items if item["id"] == fid)["commits"]
            if C not in commits:
                commits.append(C)
                save_findings(team, feature, items, ports=ports)
    # update_finding acquires its own lock. Record C so Stage 7 can recognize
    # that this passing run closes the finding on C itself.
    for fid in changes["close"]:
        update_finding(team, fid, state="closed", closed=when, fixed_by=None, closed_at=C,
                       reason=f"passes in validation at C {C[:10]}", ports=ports)

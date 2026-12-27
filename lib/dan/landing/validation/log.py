from __future__ import annotations

from dan.landing.land_files import (
    LOAD_FAILURES_FILE,
)
from dan.landing.records.lines import append_row, read_rows
from dan.landing.shared.commands import now
from dan.landing.validation.findings import validation_zone
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def load_log_rows(ports: LandingPorts, team: Team) -> list[dict]:
    """Every line of the team's load-failure log (SPEC v5.5 Stage 7 steps 1 and 5, creator #7311), oldest first; []
    when there is none yet."""
    path = team.dir / LOAD_FAILURES_FILE
    return read_rows(ports.files, path) if ports.files.exists(path) else []


def append_load_log(ports: LandingPorts, team: Team, entry: dict) -> None:
    """Append one line to the team's load-failure log (SPEC v5.5 Stage 7 steps 1 and 5, creator #7311)."""
    append_row(ports.files, team.dir / LOAD_FAILURES_FILE, entry)


def load_fix_request(ports: LandingPorts, team: Team, name: str, C: str, when: str) -> bool:
    """At a test's third load failure (the caller has logged this one), ask its owning zone once to remove the test's
    dependence on time, and log the "fix request"; never a second request for the same test (SPEC v5.5 Stage 7 step 5,
    creator #7311). True when the request was sent."""
    rows = [row for row in load_log_rows(ports, team) if row.get("test") == name]
    count = sum(row["kind"] == "load failure" for row in rows)
    if count < 3 or any(row["kind"] == "fix request" for row in rows):
        return False
    zone = validation_zone(ports, team, name)
    team.notify(
        ports.zone_coordinator(team, zone),
        "REQUEST",
        f"LOAD-FAILURE {name} | zone {zone} | its third load failure in validation (C {C[:10]}). Remove its "
        f"dependence on time: wait on the event, not a clock (rule 11: a test proves an outcome, never how "
        f"fast; SPEC v5.5 Stage 7 step 5, creator #7311). This is the only request for this test; later load "
        f"failures go to land/{LOAD_FAILURES_FILE} only.",
    )
    append_load_log(
        ports,
        team,
        {
            "time": when,
            "kind": "fix request",
            "rule": 4,
            "commit": C,
            "test": name,
            "zone": zone,
            "load_failures": count,
            "reason": "rule 4: a test's third load failure asks its zone once to remove its dependence on time "
            "(SPEC v5.5 Stage 7 step 5, creator #7311)",
        },
    )
    return True


def skip_comment_only(ports: LandingPorts, team: Team, C: str, *, platform: str | None = None) -> dict:
    row = {
        "time": now(ports), "commit": C, "result": "skipped", "skipped": True,
        "reason": "comments only", "result_ids": [], "exit": 0, "tests": [],
    }
    if not getattr(team, "lab", False):
        row["v54"] = True
    if platform is not None:
        row["platform"] = platform
    append_row(ports.files, team.dir / "validation-results.jsonl", row)
    return row


def skip_validation(ports: LandingPorts, team: Team, C: str, P: str, *, platform: str | None = None) -> dict:
    """Record that C needs no validation run: nothing since the last pass P changed product code or a validation test
    (SPEC v5.5 Stage 7 step 1, creator #7311). The passing row it appends to validation-results.jsonl, tagged v54 as
    validate_one tags a non-lab row, lets v5.4's promote of C go ahead; a "skipped run" line goes to the load-failure
    log. Nothing is sent and no finding changes. Returns the row."""
    row = {
        "time": now(ports),
        "commit": C,
        "result": "pass",
        "seconds": 0,
        "tests": [],
        "skipped": True,
        "last_pass": P,
    }
    if not team.lab:
        row["v54"] = True
    if platform is not None:
        row["platform"] = platform
    append_row(ports.files, team.dir / "validation-results.jsonl", row)
    append_load_log(
        ports,
        team,
        {
            "time": row["time"],
            "kind": "skipped run",
            "rule": 5,
            "commit": C,
            "last_pass": P,
            "reason": f"rule 5: nothing since the last pass {P[:10]} changed product code or a validation test, so no "
            f"run started (SPEC v5.5 Stage 7 step 1, creator #7311)",
        },
    )
    return row

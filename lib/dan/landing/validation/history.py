from __future__ import annotations

import datetime as dt

from dan.landing.records.lines import read_rows
from dan.landing.review.records import read_landing_rows
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .ran_nothing import ran_nothing
from .row_platform import DEFAULT_PLATFORM, row_platform


def validation_rows(ports: LandingPorts, team: Team) -> list[dict]:
    path = team.dir / "validation-results.jsonl"
    rows = read_rows(ports.files, path, missing_ok=True)
    if jin2(team.m):
        # A row with no result ids and no exit is a refusal written before 12-17: it proved nothing (Wuji #15530).
        return [row for row in rows if "result_ids" in row and (row["result_ids"] or "exit" in row)]
    return rows


def last_validated(rows: list[dict]) -> str | None:
    return next((row["commit"] for row in reversed(rows) if "result_ids" in row or row["result"] in ("pass", "fail", "hung")), None)


def validate_due(rows: list[dict], target: str | None, now_ts: float, retry_s: float,
                 platforms: list[str] | None = None) -> bool:
    if platforms is None:
        platforms = [DEFAULT_PLATFORM]
    return any(_platform_due([row for row in rows if row_platform(row) == name], target, now_ts, retry_s)
               for name in platforms)


def _platform_due(rows: list[dict], target: str | None, now_ts: float, retry_s: float) -> bool:
    """Whether target needs a validation run now: not when it is the last validated commit, nor when its newest row is
    "broken", "unproven", "no checks" or a ran-nothing row, nor when its newest row
    could not run ("error", "toolchain") less than retry_s ago."""
    if target is None or target == last_validated(rows):
        return False
    latest = next((row for row in reversed(rows) if row["commit"] == target), None)
    if latest and (latest.get("result") in ("broken", "unproven", "no checks") or ran_nothing(latest)):
        return False
    return not (latest and latest.get("result") in ("error", "toolchain")
                and now_ts - dt.datetime.fromisoformat(latest["time"]).timestamp() < retry_s)


def results(ports: LandingPorts, team):
    p = team.dir / "results.jsonl"
    return read_rows(ports.files, p, missing_ok=True)


def stage6_passed(rows: list[dict], C: str) -> bool:
    latest = {row_platform(row): row for row in rows if row["commit"] == C}
    return bool(latest) and all(
        row.get("result") == "pass" and all(test["result"] in ("pass", "load") for test in row["tests"])
        for row in latest.values()
    )


def last_pass(rows: list[dict], C: str) -> str | None:
    return next(
        (row["commit"] for row in reversed(rows) if row["commit"] != C and stage6_passed(rows, row["commit"])),
        None,
    )


def landed_hashes(ports: LandingPorts, team: Team) -> dict[str, str]:
    """Map every member of a landed set to its landing commit."""
    rows = read_landing_rows(team, ports=ports)
    return {wo: row["hash"] for row in rows if row.get("hash") for wo in row["wos"]}


def landings(ports: LandingPorts, team: Team) -> list[tuple[str, str, str | None]]:
    """Landed work orders in landing order: [(hash, wo, zone)]."""
    rows = read_landing_rows(team, ports=ports)
    return [(row["hash"], row["wos"][0], row.get("zone")) for row in rows if row.get("hash")]

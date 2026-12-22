from __future__ import annotations

import datetime as dt
import json
import re
from functools import partial
from pathlib import Path

from dan.failures.failing_files import lane_failing_files
from dan.failures.strip_colour import lane_strip_colour
from dan.failures.vitest_summary import lane_vitest_summary
from dan.landing.queue.followups import report_slow_tests
from dan.landing.queue.timing import slow_tests_flag, slowest_steps, stage2_record
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

# The log lines that say what ran and how it ended: cargo's "Running <binary>" and "test result:", XCTest's
# "Executed N tests", Swift Testing's "Test run with N tests", pytest's "N passed" and "N failed"; vitest's
# summaries are lane_vitest_summary's.
_SUMMARY = r"^\s*Running |test result:|Executed \d+ tests?|Test run with \d+ tests?\b|\b\d+ (passed|failed)\b"


def zit_log_lines(text: str, failed: bool) -> list[str]:
    """The summary lines of a test log's colour-stripped text, each stripped, in order; then, when the run failed, a
    `failing: <file>` line for each test file vitest names as failing (lane_failing_files)."""
    lines = [line.strip() for line in lane_strip_colour(text).splitlines()
             if re.search(_SUMMARY, line) or lane_vitest_summary(line) is not None]
    if failed:
        lines += [f"failing: {file}" for file in lane_failing_files(text)]
    return lines


def zit_slow_tests(ports: LandingPorts, team: Team, folder: Path, zone: str, results: list[dict]) -> None:
    """Flag a zone's ZIT run whose test steps ran over the limit (R-35; production D463's slow_tests_flag): log the
    flag with the zone's commit (@- in folder, its HEAD; "unknown" when it cannot be read) and report it through report_slow_tests
    as source G4, whose REQUEST asks for the fix in the zone's next squash (slow_squash_request). A step's run is its
    zone-test records' intervals (its "records", resolved against folder; one record_row each), so time outside them
    (the queue, a lock, a sweep before zone-tool's clock) is not counted. A record that cannot be read, or whose time
    is before the second the step started in, is not its run; a record named twice is read once, as the file holds
    its last run. The step's "queued" rides on its first record row, for the flag's queued_s. A step with no record
    it ran keeps its stage2_record row when that row carries "queued" or "ran"; else its seconds hold a queue wait
    that cannot be split, so it reports no run time. Under the limit: nothing. A flag, never a hold: any other error is logged and
    nothing raises."""
    try:
        flag = slow_tests_flag([row for result in results for row in _step_rows(ports, folder, result)])
        if flag is None:
            return
        try:
            commit = ports.history.resolve_revision(folder, "@-")[1]
        except Exception:
            commit = "unknown"
        team.log({"time": now(ports), "zit": f"zone/{zone}", "commit": commit, "slow_tests": flag})
        report_slow_tests(team, flag, f"zit zone/{zone}", "G4", {"wo": f"zone/{zone}", "stage": "G4",
                                "commit": commit},
                               request=partial(slow_squash_request, ports), ports=ports)
    except Exception as ex:
        team.log({"time": now(ports), "zit": f"zone/{zone}", "slow_tests_error": f"{type(ex).__name__}: {ex}"})


def _step_rows(ports: LandingPorts, folder: Path, result: dict) -> list[dict]:
    """The step's rows: a record_row per record it ran, the first carrying its "queued", else its one stage2_record
    row when it carries "queued" or "ran", else none."""
    paths = dict.fromkeys(folder / path for path in result.get("records", ()))
    records = [record for record in (_read_record(ports, path) for path in paths) if record and _ran_in(record, result)]
    if not records:
        return [row for row in stage2_record([result]) if "queued" in row or "ran" in row]
    rows = [ports.record_row(result["name"], record) for record in records]
    if "queued" in result:
        rows[0]["queued"] = result["queued"]
    return rows


def _read_record(ports: LandingPorts, path: Path) -> dict | None:
    """The record at path, or None when it cannot be read or parsed."""
    try:
        return json.loads(ports.files.read_text(path))
    except (OSError, ValueError):
        return None


def _ran_in(record: dict, result: dict) -> bool:
    """Whether the record's run began at or after the step's start, to the whole second (zone-tool writes the record's
    time in whole seconds, so a run that began in the step's own second still counts); a step with no "start" keeps
    every record."""
    return ("start" not in result
            or dt.datetime.fromisoformat(record["time"]).timestamp() >= int(result["start"]))


def slow_squash_request(ports: LandingPorts, team: Team, entry: dict) -> str:
    """The REQUEST that routes a slow-tests follow-up opened at a zone's ZITs (G4, R-35) or a landing's G7 to its zone
    as a work order, to land in the zone's next squash with --fixes; the publish of that squash closes the follow-up."""
    source = entry["from"]
    return (f"SLOW TESTS FOLLOW-UP {entry['id']} | zone {entry['zone']} | ran in {source['wo']} at {source['stage']}, "
            f"commit {source['commit'][:10]} | tests ran {entry['total_s'] / 60:.1f} min of run time (R-35 limit 15) "
            f"| slowest: {slowest_steps(entry['steps'])}. Route it as a work order: find why these tests take "
            "that long and write it up in a report; the team's designer reviews it and takes it to Bob if it needs a "
            f"rule change. Land it in the zone's next squash, codeteam-land {team.manifest} squash {entry['zone']} "
            f"--fixes {entry['id']}, whose publish closes the follow-up. Nothing is held.")

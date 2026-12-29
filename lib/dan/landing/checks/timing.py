from __future__ import annotations

import datetime as dt
import json
import shlex
from functools import partial
from pathlib import Path

import dan.landing.landing.membership as landing_membership
from dan.landing.folders.timings import slow_squash_request
from dan.landing.queue.followups import report_slow_tests
from dan.landing.queue.timing import reported_flag, slow_tests_flag
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_row(step: str, record: dict) -> dict:
    """The slow-tests row of one zone-test record against step: its result, its seconds as "ran", its run on the
    clock as "start" and "end" (epoch seconds: the record's time, plus its seconds) and, when the record has a number
    in build_seconds, that as its "build"."""
    start = dt.datetime.fromisoformat(record["time"]).timestamp()
    row = {
        "step": step,
        "result": record["result"].lower(),
        "seconds": record["seconds"],
        "ran": record["seconds"],
        "start": start,
        "end": start + record["seconds"],
    }
    build = record.get("build_seconds")
    if isinstance(build, (int, float)) and not isinstance(build, bool):
        row["build"] = build
    return row


def g7_slow_tests(ports: LandingPorts, team: Team, folder: Path, rec: dict) -> None:
    """Flag a landing whose G7 integration tests ran over the limit (production's slow_tests_flag), from the test
    records in folder (.test-record*.json) written since the landing (rec["time"]). A record belongs to the first
    step of rec["g7"] whose command names it: `--key <its key>`, or `DIR=<d>` when its key starts "one <d>" and its
    group is integration; each record counts once. A record's seconds is its run time, build included, with no queue
    or lock wait: zone-tool starts its clock inside the job, after both waits, and records now minus that start. Rows
    run side by side count once, and the build is left out. Over the limit:
    log the flag naming every member's change (landing_members, joined ", ") and the landing's commit (a batch's
    position, a squash's commit), and report it through report_slow_tests as source G7 with every member's zone as
    its wo, whose REQUEST asks for the fix in the zone's next squash (slow_squash_request). No G7 steps, or under the
    limit: nothing. A flag, never a hold: any error is logged, naming the changes as the flag does once they are
    read (before that, rec's change_id), and nothing raises."""
    steps = rec.get("g7", [])
    if not steps:
        return
    name = rec.get("change_id")
    try:
        members = landing_membership.landing_members(rec)
        name = ", ".join(member["change_id"] for member in members)
        flag = slow_tests_flag(_rows(ports, folder, steps, dt.datetime.fromisoformat(rec["time"])), raw=True)
        if flag is None:
            return
        commit = rec["position"] if "batch" in rec else rec["commit"]
        team.log({"time": now(ports), "g7": name, "commit": commit, "slow_tests": reported_flag(flag)})
        report_slow_tests(
            team,
            flag,
            f"landing {name}",
            "combined integration tests",
            {"wo": ", ".join(f"zone/{member['zone']}" for member in members), "stage": "combined integration tests", "commit": commit},
            request=partial(slow_squash_request, ports),
            ports=ports,
        )
    except Exception as e:
        team.log({"time": now(ports), "g7": name, "slow_tests_error": f"{type(e).__name__}: {e}"})


def _rows(ports: LandingPorts, folder: Path, steps: list[dict], since: object) -> list[dict]:
    """One slow-tests row per record in folder written at or after `since` that a step's command names, against the
    first such step, in the records' file-name order. A row carries the record's start and end (epoch seconds: the
    record's time, plus its seconds) and, when the record has a number in build_seconds, that as its build
    (record_row)."""
    words = [shlex.split(step["command"]) for step in steps]
    rows = []
    for path in sorted(ports.files.glob(folder, ".test-record*.json")):
        record = json.loads(ports.files.read_text(path))
        if dt.datetime.fromisoformat(record["time"]) < since:
            continue
        step = next((s for s, w in zip(steps, words) if _names(w, record)), None)
        if step is not None:
            rows.append(record_row(step["step"], record))
    return rows


def _names(words: list[str], record: dict) -> bool:
    """Whether a command's words name the record: `--key <key>`, or `DIR=<d>` for an integration record keyed
    "one <d> ..." (zone-test-one's key)."""
    if record["key"] in {value for flag, value in zip(words, words[1:]) if flag == "--key"}:
        return True
    dirs = {w[len("DIR=") :] for w in words if w.startswith("DIR=")}
    return record.get("group") == "integration" and record["key"].split()[:2] in [["one", d] for d in dirs]

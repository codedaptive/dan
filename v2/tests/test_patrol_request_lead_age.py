# codechi:test zut
import json

import pytest

from dan.patrol.lead_start import lead_start
from dan.patrol.request_rebases import request_rebases
from dan.patrol.work_order_records import work_order_records


@pytest.mark.parametrize("rows,rebases,expected", [
    (3, 0, ["loop: REBASED example 3+ times"]),
    (2, 0, []),
    (2, 2, []),
    (1, 3, ["loop: REBASED example 3+ times"]),
])
def test_request_rebases(patrol_inputs, tmp_path, rows, rebases, expected):
    ports = patrol_inputs(tmp_path)
    checks = tmp_path / "checks"
    ports.files.ensure_folder(checks)
    ports.files.write_text(
        checks / "example.jsonl",
        "".join(json.dumps({"carried_from": "previous"}) + "\n" for _ in range(rows))
        + json.dumps({"exit": 0, "own_diff": "x"}) + "\n",
    )
    records = [{"tree": str(tmp_path / "tree"), "zone": "loop", "wo": "example", "rebases": rebases}]
    assert request_rebases(ports.files, tmp_path, records) == expected


@pytest.mark.parametrize("joined,expected", [
    pytest.param("2026-12-12T08:00:00Z", [], id="joined"),
    pytest.param(None, ["loop: REBASED example 3+ times"], id="unjoined"),
])
def test_request_rebases_work_order_records(patrol_inputs, tmp_path, joined, expected):
    ports = patrol_inputs(tmp_path)
    land = tmp_path / "land"
    ports.files.ensure_folder(land / "wo")
    record = {"tree": str(tmp_path / "tree"), "zone": "loop", "wo": "example", "rebases": 3}
    if joined is not None:
        record["joined"] = joined
    ports.files.write_text(land / "wo" / "example.json", json.dumps(record))
    records = work_order_records(ports.files, land)
    assert request_rebases(ports.files, land, records) == expected


OLD = ["loop: OLD LEAD on example, started over 4 h ago"]


@pytest.mark.parametrize("start,ended,joined,marker_time,expected", [
    pytest.param("2026-12-12T07:59:00Z", False, False, 1797076800, OLD, id="not-joined-fresh"),
    pytest.param("2026-12-12T07:59:00Z", False, False, 1797058800, OLD, id="not-joined-stale"),
    pytest.param("2026-12-12T07:59:00Z", False, True, 1797076800, [], id="joined-fresh"),
    pytest.param("2026-12-12T07:59:00Z", False, True, 1797058800, [], id="joined-stale"),
    pytest.param("2026-12-12T08:00:00Z", False, False, 1797076800, []),
    pytest.param("2026-12-12T08:01:00Z", False, False, 1797076800, []),
    pytest.param("2026-12-12T07:59:00Z", True, False, 1797076800, []),
])
def test_lead_start(patrol_inputs, tmp_path, start, ended, joined, marker_time, expected):
    ports = patrol_inputs(tmp_path)
    tree = tmp_path / "tree"
    ports.files.ensure_folder(tree)
    transcript = tmp_path / "session.jsonl"
    subagents = transcript.with_suffix("") / "subagents"
    ports.files.ensure_folder(subagents)
    ports.files.write_text(
        subagents / "agent-abc.jsonl",
        json.dumps({"type": "user", "timestamp": start,
                    "message": {"role": "user", "content": f"Request folder: {tree}. go"}}) + "\n"
        + json.dumps({"type": "assistant" if ended else "user", "timestamp": "2026-12-12T11:59:00Z",
                      "message": {"role": "assistant" if ended else "user", "content": "Done" if ended else "Continue",
                                  **({"stop_reason": "end_turn"} if ended else {})}}) + "\n",
    )
    ports.files.write_text(tree / ".lead", "lead")
    ports.files.set_times_ns(tree / ".lead", marker_time * 1_000_000_000, marker_time * 1_000_000_000)
    land = tmp_path / "land"
    ports.files.ensure_folder(land / "wo")
    record = {"tree": str(tree), "zone": "loop", "wo": "example"}
    if joined:
        record["joined"] = "2026-12-12T08:00:00Z"
    ports.files.write_text(land / "wo" / "example.json", json.dumps(record))
    lines = lead_start(ports.files, work_order_records(ports.files, land),
                       {"loop": {"transcript": str(transcript)}}, 1797076800)
    assert lines == expected

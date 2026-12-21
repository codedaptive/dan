# codechi:test zut
import json

import pytest

from dan.patrol.lead_start import lead_start
from dan.patrol.request_rebases import request_rebases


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


@pytest.mark.parametrize("start,ended,expected", [
    ("2026-12-12T07:59:00Z", False, ["loop: OLD LEAD on example, started over 4 h ago"]),
    ("2026-12-12T08:00:00Z", False, []),
    ("2026-12-12T08:01:00Z", False, []),
    ("2026-12-12T07:59:00Z", True, []),
])
def test_lead_start(patrol_inputs, tmp_path, start, ended, expected):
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
    records = [{"tree": str(tree), "zone": "loop", "wo": "example"}]
    assert lead_start(ports.files, records, {"loop": {"transcript": str(transcript)}}, 1797076800) == expected

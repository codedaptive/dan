# codechi:test rit
"""Stalled-wait judgements use the target lead's own records."""
import json
from types import SimpleNamespace

import pytest
from dan.patrol.patrol_stalled_waits import patrol_stalled_waits


@pytest.mark.parametrize("resumed", [False, True], ids=["initial", "rework"])
@pytest.mark.parametrize(
    "state,finished,inside,expected",
    [
        pytest.param("blocked", False, False, False, id="blocked-lead-quiet-tree"),
        pytest.param("quiet", False, False, False, id="quiet-lead-no-stalled-wait"),
        pytest.param("retry wait", False, False, False, id="retry-lead-no-stalled-wait"),
        pytest.param("blocked", True, True, True, id="dead-lead-reports-stalled-despite-occupant"),
    ],
)
def test_patrol_stalled_waits_uses_lead_state(patrol_inputs, tmp_path, monkeypatch, state, finished, inside, expected, resumed):
    ports = patrol_inputs(tmp_path)
    root = tmp_path / "team"
    tree = root / "wo" / "alpha" / "target"
    ports.files.ensure_folder(tree)
    ports.files.ensure_folder((root / "land" / "wo"))
    ledger = root / "workcrews" / "alpha"
    ports.files.ensure_folder(ledger)
    ports.files.write_text((ledger / ".ledger.md"), "waiter · waits for target · -\n")
    team = SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": False}},
                           lane_dir=lambda lane: root / "workcrews" / lane)
    transcript = tmp_path / "session.jsonl"
    folder = tmp_path / "session" / "subagents"
    ports.files.ensure_folder(folder)
    rows = [{"type": "user", "message": {"content": f"Work in {tmp_path / 'old' if resumed else tree}"}}]
    if resumed:
        rows.append({"type": "attachment", "attachment": {"type": "queued_command",
                     "prompt": f'<agent-message from="sender">\nWork now in {tree}'}})
    if state == "blocked":
        rows.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "tool1", "name": "Bash", "input": {"command": "build"}}
        ]}})
    elif state == "retry wait":
        rows.append({"type": "api-request", "timestamp": "1970-01-12T11:46:40+00:00"})
    ports.files.write_text((folder / "agent-lead.jsonl"), "".join(json.dumps(row) + "\n" for row in rows))
    ports.files.write_text((folder / "agent-lead.meta.json"), json.dumps({"finished": finished}))
    if inside:
        ports.ledger.occupied.add(tree)
    records = [{"wo": "target", "zone": "alpha", "tree": str(tree)}]
    lines = patrol_stalled_waits(ports, team, {"alpha": {}}, records, frozenset(), frozenset(), 1_800_000_000,
                                 {"alpha": {"transcript": str(transcript)}})
    if expected:
        assert lines == [f"alpha: STALLED WAIT on target: waiter wait for it, and it has had no lead and no "
                         f"commit for over 4 h ({tree}). Give it a lead, or tell the work waiting on it why it waits."]
    else:
        assert lines == []

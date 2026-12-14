"""Stalled-wait judgements use the target lead's own records."""
import json
from types import SimpleNamespace

import pytest

from conftest import integration_module
from codeteam2.patrol_stalled_waits import patrol_stalled_waits
from codeteam2.program import v1

pytestmark = integration_module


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
def test_patrol_stalled_waits_uses_lead_state(tmp_path, monkeypatch, state, finished, inside, expected, resumed):
    root = tmp_path / "team"
    tree = root / "wo" / "alpha" / "target"
    tree.mkdir(parents=True)
    (root / "land" / "wo").mkdir(parents=True)
    ledger = root / "workcrews" / "alpha"
    ledger.mkdir(parents=True)
    (ledger / ".ledger.md").write_text("waiter · waits for target · -\n")
    team = SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": False}},
                           lane_dir=lambda lane: root / "workcrews" / lane)
    transcript = tmp_path / "session.jsonl"
    folder = tmp_path / "session" / "subagents"
    folder.mkdir(parents=True)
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
    (folder / "agent-lead.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    (folder / "agent-lead.meta.json").write_text(json.dumps({"finished": finished}))
    if inside:
        monkeypatch.chdir(tree)
    monkeypatch.setattr(v1, "_CWDS", None)
    records = [{"wo": "target", "zone": "alpha", "tree": str(tree)}]
    lines = patrol_stalled_waits(team, {"alpha": {}}, records, frozenset(), frozenset(), 1_800_000_000,
                                 {"alpha": {"transcript": str(transcript)}})
    if expected:
        assert lines == [f"alpha: STALLED WAIT on target: waiter wait for it, and it has had no lead and no "
                         f"commit for over 4 h ({tree}). Give it a lead, or tell the work waiting on it why it waits."]
    else:
        assert lines == []

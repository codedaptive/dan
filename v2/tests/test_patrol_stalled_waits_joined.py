# codechi:test zut
import json
from types import SimpleNamespace

import pytest
from dan.patrol.patrol_stalled_waits import patrol_stalled_waits
from dan.patrol.work_order_records import work_order_records


@pytest.mark.parametrize("marker_time", [pytest.param(1_800_000_000, id="fresh"),
                                         pytest.param(1_799_982_000, id="stale")])
@pytest.mark.parametrize("joined,expected", [pytest.param(True, [], id="joined"),
                                             pytest.param(False, ["alpha: STALLED WAIT"], id="not-joined")])
def test_patrol_stalled_waits_joined(patrol_inputs, tmp_path, marker_time, joined, expected):
    ports = patrol_inputs(tmp_path)
    root = tmp_path / "team"
    land = root / "land"
    tree = root / "wo" / "alpha" / "target"
    ports.files.ensure_folder(tree)
    ports.files.write_text(tree / ".lead", "lead")
    ports.files.set_times_ns(tree / ".lead", marker_time * 1_000_000_000, marker_time * 1_000_000_000)
    ports.files.ensure_folder(land / "wo")
    record = {"wo": "target", "zone": "alpha", "tree": str(tree)}
    if joined:
        record["joined"] = "2026-12-12T08:00:00Z"
    ports.files.write_text(land / "wo" / "target.json", json.dumps(record))
    ledger = root / "workcrews" / "alpha"
    ports.files.ensure_folder(ledger)
    ports.files.write_text(ledger / ".ledger.md", "waiter · waits for target · -\n")
    ports.ledger.activity[tree] = 1_799_982_000
    team = SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": False}})
    lines = patrol_stalled_waits(ports, team, {"alpha": {}}, work_order_records(ports.files, land),
                                 frozenset(), frozenset(), 1_800_000_000, {})
    assert [line.split(" on ")[0] for line in lines] == expected

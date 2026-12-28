# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders.request_rebases import request_rebases
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize("records,expected", [
    pytest.param([
        ("w3.json", {"wo": "w3", "zone": "web", "tree": "/t", "rebases": 4}),
        ("w1.json", {"wo": "w1", "zone": "app", "tree": "/t"}),
        ("w2.json", {"wo": "w2", "zone": "api", "tree": "/t", "rebases": "3"}),
        ("done.landed.json", {"wo": "done", "zone": "app", "rebases": 9}),
        ("old.retired.json", {"wo": "old", "zone": "app", "rebases": 8}),
        ("bad.json", "not json"),
        ("list.json", '[{"wo": "list", "rebases": 5}]'),
        ("nozone.json", {"wo": "nozone", "tree": "/t", "rebases": 5}),
    ], [{"wo": "w1", "zone": "app", "rebases": 0},
        {"wo": "w2", "zone": "api", "rebases": 0},
        {"wo": "w3", "zone": "web", "rebases": 4}], id="open-records-in-filename-order"),
    pytest.param([], [], id="no-records"),
])
def test_request_rebases(ports, monkeypatch, records, expected):
    team = SimpleNamespace(dir=Path("/team"))
    ports.files.ensure_folder(team.dir / "wo")
    for name, record in records:
        ports.files.write_text(team.dir / "wo" / name, record if isinstance(record, str) else json.dumps(record))
    for name in ("write", "write_text", "write_atomic", "append", "remove", "remove_tree",
                 "move_atomic", "ensure_folder", "touch", "set_times_ns", "set_times", "chmod",
                 "symlink", "hardlink", "copy_metadata_and_bytes", "clone_tree", "write_locked",
                 "temporary_folder", "discard_folder"):
        monkeypatch.setattr(ports.files, name, Mock(side_effect=AssertionError("request_rebases must not write")))
    assert request_rebases(ports, team) == expected

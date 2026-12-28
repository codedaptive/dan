# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review.held_requests import held_requests
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize("records,expected", [
    pytest.param([
        ("w3.json", {"wo": "w3", "zone": "web", "tree": "/t",
                    "held": {"because": "review", "at": "2026-01-03"}}),
        ("w1.json", {"wo": "w1", "zone": "app", "tree": "/t",
                    "held": {"because": "tests", "at": "2026-01-01"}}),
        ("w2.json", {"wo": "w2", "zone": "api", "tree": "/t"}),
        ("w4.json", {"wo": "w4", "zone": "api", "tree": "/t", "held": {}}),
        ("done.landed.json", {"wo": "done", "zone": "app",
                              "held": {"because": "landed", "at": "2026-01-02"}}),
        ("old.retired.json", {"wo": "old", "zone": "app",
                              "held": {"because": "retired", "at": "2026-01-02"}}),
        ("bad.json", "not json"),
        ("list.json", '[{"wo": "list", "held": {"because": "x", "at": "y"}}]'),
        ("nozone.json", {"wo": "nozone", "tree": "/t", "held": {"because": "x", "at": "y"}}),
    ], [{"wo": "w1", "zone": "app", "held": {"because": "tests", "at": "2026-01-01"}},
        {"wo": "w3", "zone": "web", "held": {"because": "review", "at": "2026-01-03"}}],
        id="held-open-records-in-wo-order"),
    pytest.param([("w1.json", {"wo": "w1", "zone": "app", "tree": "/t"}),
                  ("w2.json", {"wo": "w2", "zone": "api", "tree": "/t", "held": None})],
                 [], id="none-held"),
])
def test_held_requests(ports, monkeypatch, records, expected):
    team = SimpleNamespace(dir=Path("/team"))
    ports.files.ensure_folder(team.dir / "wo")
    for name, record in records:
        ports.files.write_text(team.dir / "wo" / name, record if isinstance(record, str) else json.dumps(record))
    for name in ("write", "write_text", "write_atomic", "append", "remove", "remove_tree",
                 "move_atomic", "ensure_folder", "touch", "set_times_ns", "set_times", "chmod",
                 "symlink", "hardlink", "copy_metadata_and_bytes", "clone_tree", "write_locked",
                 "temporary_folder", "discard_folder"):
        monkeypatch.setattr(ports.files, name, Mock(side_effect=AssertionError("held_requests must not write")))
    assert held_requests(ports, team) == expected

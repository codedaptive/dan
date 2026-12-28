# codechi:test zut
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders.carried_rows import carried_rows
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize("files,wo,expected", [
    pytest.param({"w1.jsonl": '{"result":"pass","carried_from":"old"}\n'
                               '{"result":"fail"}\ngarbage\n[1,2]\n'
                               '{"carried_from":null,"result":"skip"}\n'},
                 "w1", [{"result": "pass", "carried_from": "old"},
                        {"carried_from": None, "result": "skip"}], id="mixed-rows"),
    pytest.param({}, "w1", [], id="missing-file"),
    pytest.param({"w2.jsonl": '{"carried_from":"old"}\n'}, "w1", [], id="other-work-order"),
])
def test_carried_rows(ports, monkeypatch, files, wo, expected):
    team = SimpleNamespace(dir=Path("/team"))
    ports.files.ensure_folder(team.dir / "checks")
    for name, content in files.items():
        ports.files.write_text(team.dir / "checks" / name, content)
    for name in ("write", "write_text", "write_atomic", "append", "remove", "remove_tree",
                 "move_atomic", "ensure_folder", "touch", "set_times_ns", "set_times", "chmod",
                 "symlink", "hardlink", "copy_metadata_and_bytes", "clone_tree", "write_locked",
                 "temporary_folder", "discard_folder"):
        monkeypatch.setattr(ports.files, name, Mock(side_effect=AssertionError("carried_rows must not write")))
    assert carried_rows(ports, team, wo) == expected

import json
from pathlib import Path

import pytest

from codeteam2.scheduler.model_turns_path import model_turns_path
from codeteam2.scheduler.record_model_turn import record_model_turn
from codeteam2.scheduler.model_turn_at import model_turn_at


@pytest.mark.parametrize("initial, writes, expected", [
    (None, [("opus", 100.0)], {"opus": 100.0}),
    ('{"opus": 200.0}', [("opus", 100.0)], {"opus": 200.0}),
    ('{"opus": 100.0}', [("haiku", 200.0)], {"opus": 100.0, "haiku": 200.0}),
    ("bad json", [("opus", 100.0)], {"opus": 100.0}),
])
def test_record_model_turn(tmp_path, initial, writes, expected):
    path = tmp_path / "nested" / "turns.json"
    if initial is not None:
        path.parent.mkdir()
        path.write_text(initial)
    for family, epoch in writes:
        record_model_turn(family, epoch, path)
    assert json.loads(path.read_text()) == expected
    for family, epoch in expected.items():
        assert model_turn_at(family, path) == epoch


@pytest.mark.parametrize("content, family, expected", [
    ('{"opus": 100.0, "haiku": 200.0}', "haiku", 200.0),
    ('{"opus": 100.0}', "haiku", None),
    ("bad json", "opus", None),
    (None, "opus", None),
])
def test_model_turn_at(tmp_path, content, family, expected):
    path = tmp_path / "turns.json"
    if content is not None:
        path.write_text(content)
    assert model_turn_at(family, path) == expected


@pytest.mark.parametrize("name", ["first.json", "second.json"])
def test_model_turns_path(tmp_path, monkeypatch, name):
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "before.json"))
    assert model_turns_path() == tmp_path / "before.json"
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / name))
    assert model_turns_path() == tmp_path / name
    monkeypatch.delenv("CODETEAM_MODEL_TURNS")
    assert model_turns_path() == Path.home() / ".local/state/codeteam2/model-turns.json"

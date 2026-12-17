# codechi:test rit
import json

import pytest
from dan.scheduler.model_turn_at import model_turn_at
from dan.scheduler.record_model_turn import record_model_turn
from dan.testing import scheduler as loop


@pytest.mark.parametrize("initial, writes, expected", [
    (None, [("opus", 100.0)], {"opus": 100.0}),
    ('{"opus": 200.0}', [("opus", 100.0)], {"opus": 200.0}),
    ('{"opus": 100.0}', [("haiku", 200.0)], {"opus": 100.0, "haiku": 200.0}),
    ("bad json", [("opus", 100.0)], {"opus": 100.0}),
])
def test_record_model_turn(tmp_path, initial, writes, expected):
    path = tmp_path / "nested" / "turns.json"
    if initial is not None:
        loop.write(path, initial)
    for family, epoch in writes:
        record_model_turn(loop.files, family, epoch, path)
    assert json.loads(loop.files.read_text(path)) == expected
    for family, epoch in expected.items():
        assert model_turn_at(loop.files, family, path) == epoch


@pytest.mark.parametrize("content, family, expected", [
    ('{"opus": 100.0, "haiku": 200.0}', "haiku", 200.0),
    ('{"opus": 100.0}', "haiku", None),
    ("bad json", "opus", None),
    (None, "opus", None),
])
def test_model_turn_at(tmp_path, content, family, expected):
    path = tmp_path / "turns.json"
    if content is not None:
        loop.write(path, content)
    assert model_turn_at(loop.files, family, path) == expected

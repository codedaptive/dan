# codechi:test zut
"""The loop reads its model turns path at each call."""
from pathlib import Path

import pytest
from codeteam2.program import model_turns_path


@pytest.mark.parametrize("name", ["first.json", "second.json"])
def test_model_turns_path(tmp_path, monkeypatch, name):
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "before.json"))
    assert model_turns_path() == tmp_path / "before.json"
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / name))
    assert model_turns_path() == tmp_path / name
    monkeypatch.delenv("CODETEAM_MODEL_TURNS")
    assert model_turns_path() == Path.home() / ".local/state/codeteam2/model-turns.json"

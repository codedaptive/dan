import importlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share" / "claude-hooks"))
import zone_guard


@pytest.mark.parametrize("contents,expected", [
    pytest.param('[seats]\norchestrator = "X"\n', "X", id="named-seat"),
    pytest.param('product = "example"\n', "Orchestrator", id="no-seats"),
    pytest.param(None, "Orchestrator", id="missing-manifest"),
])
def test_config_orchestrator_seat_name(tmp_path, monkeypatch, contents, expected):
    manifest = tmp_path / "team.toml"
    if contents is not None:
        manifest.write_text(contents, encoding="utf-8")
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.delenv("CODETEAM_SWT", raising=False)
    monkeypatch.setattr(zone_guard, "config", getattr(zone_guard, "config", None), raising=False)
    monkeypatch.delitem(sys.modules, "zone_guard.config", raising=False)
    config = importlib.import_module("zone_guard.config")
    assert config.ORC == expected

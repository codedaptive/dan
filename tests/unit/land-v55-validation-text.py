"""Unit contracts for validation finding requests across landing versions."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_validation_text", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "load_findings", Mock(return_value=[]))
    monkeypatch.setattr(cl, "save_findings", Mock())
    monkeypatch.setattr(cl, "published_zone", Mock(return_value="app"))
    monkeypatch.setattr(cl, "validation_zone", Mock(return_value="app"))
    monkeypatch.setattr(cl, "landing_fix_note", Mock(side_effect=lambda team, commit: "" if team.v55 else " [landing note]"))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected command")))
    return SimpleNamespace(v55=True, manifest="<manifest>", dir=tmp_path, notify=Mock())


@pytest.mark.parametrize("v55, blame, recipient, command", [
    pytest.param(True, None, "Coord-app", "codeteam-land <manifest> squash app --fixes validation#1", id="v55"),
    pytest.param(True, {"zone": "web", "note": "; bisect points to web", "bisect": {"change": "abc"}},
                 "Coord-web", "codeteam-land <manifest> squash web --fixes validation#1", id="blamed-zone"),
    pytest.param(False, None, "Coord-app", "codeteam-land <manifest> land <wo> --fixes validation#1", id="v54"),
])
def test_validation_request_tokens(team, v55, blame, recipient, command):
    team.v55 = v55
    if blame is None:
        cl.open_validation_finding(team, "1234567890abcdef", {"name": "app", "result": "fail"}, "now")
    else:
        cl.open_validation_finding(team, "1234567890abcdef", {"name": "app", "result": "fail"}, "now", blame)
    team.notify.assert_called_once()
    actual_recipient, kind, text = team.notify.call_args.args
    assert (actual_recipient, kind) == (recipient, "REQUEST")
    assert command in text
    if v55:
        assert "land <wo>" not in text
    else:
        assert "Route as a work order" in text
        assert text.endswith(" [landing note]")
    if blame is None:
        for token in ("validation#1", "app", "1234567890"):
            assert token in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

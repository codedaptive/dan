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


def test_v55_validation_request_has_exact_squash_message(team):
    cl.open_validation_finding(team, "1234567890abcdef", {"name": "app", "result": "fail"}, "now")
    team.notify.assert_called_once_with(
        "Coord-app", "REQUEST",
        "FIX-FORWARD validation#1 | zone app | test app | C 1234567890 | "
        "app fails in validation at C 1234567890. Route as a request for a lead; "
        "the fix goes up in the zone's next squash: codeteam-land <manifest> squash app --fixes validation#1.",
    )


def test_v55_validation_request_uses_blamed_zone(team):
    blame = {"zone": "web", "note": "; bisect points to web", "bisect": {"change": "abc"}}
    cl.open_validation_finding(team, "1234567890abcdef", {"name": "app", "result": "fail"}, "now", blame)
    team.notify.assert_called_once()
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-web", "REQUEST")
    assert text.endswith("Route as a request for a lead; the fix goes up in the zone's next squash: "
                         "codeteam-land <manifest> squash web --fixes validation#1.")
    assert "land <wo>" not in text


def test_v54_validation_request_keeps_work_order_and_landing_note(team):
    team.v55 = False
    cl.open_validation_finding(team, "1234567890abcdef", {"name": "app", "result": "fail"}, "now")
    team.notify.assert_called_once_with(
        "Coord-app", "REQUEST",
        "FIX-FORWARD validation#1 | zone app | test app | C 1234567890 | "
        "app fails in validation at C 1234567890. Route as a work order; it lands with "
        "codeteam-land <manifest> land <wo> --fixes validation#1. [landing note]",
    )


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

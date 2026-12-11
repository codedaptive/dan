"""Rekind open findings and route them as newly filed findings."""
import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_rekind_finding")


@pytest.mark.parametrize("old_kind, new_kind", [
    pytest.param("spec", "security", id="spec-to-security"),
    pytest.param("comment", "other", id="comment-to-code"),
])
def test_rekind_finding(tmp_path, monkeypatch, old_kind, new_kind):
    monkeypatch.setenv("CODETEAM_SESSION", "Reviewer")
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchangeid123", "commit": "commit123456789"}))
    monkeypatch.setattr(cl, "now", lambda: "now")
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "Coord-" + zone)
    route = Mock()
    monkeypatch.setattr(cl, "security_fix_forward", route)
    team = SimpleNamespace(v55=True, dir=tmp_path, zones={"app": []}, manifest="team.toml",
                           notify=Mock(), m={}, c=lambda key, default: default)
    args = SimpleNamespace(feature="full", wo=None, same_as=None, zone="app", where="a.py:3",
                           severity=2, kind=old_kind, what="broken", belongs="app")

    cl.cmd_finding(team, args)
    fid = "fullchangeid123#1"
    batch = tmp_path / "fix-forward" / "docs-app.json"
    if old_kind == "comment":
        assert fid in json.loads(batch.read_text())["fixes"]
    team.notify.reset_mock()

    cl.rekind_finding(team, SimpleNamespace(id=fid, kind=new_kind, severity=None, zone=None))

    row, = json.loads((tmp_path / "findings" / "fullchangeid123.json").read_text())
    assert (row["id"], row["kind"], row["state"]) == ("fullchangeid123#1", new_kind, "open")
    if new_kind == "security":
        route.assert_called_once_with(team, row, "change fullchangeid123 at commit123456",
                                      "codeteam-land team.toml squash app --fixes fullchangeid123#1")
    else:
        assert fid not in json.loads(batch.read_text())["fixes"]
        recipient, kind, text = team.notify.call_args.args
        assert (recipient, kind) == ("Coord-app", "REQUEST")
        assert "FIX-FORWARD fullchangeid123#1 |" in text
        assert "squash app --fixes fullchangeid123#1" in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

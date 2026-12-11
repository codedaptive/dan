"""Landing-set completion after publication."""
import importlib
import json
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_publish_sets", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def unit(tmp_path, monkeypatch):
    class PublishRefused(Exception):
        pass
    class JjError(Exception):
        pass
    jj = SimpleNamespace(publish=Mock(return_value="target"), PublishRefused=PublishRefused, JjError=JjError)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "base"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "now", lambda: "now")
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app", "orc"]))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "Orchestrator" if zone == "orc" else "Coord-" + zone)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "orc"])
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl, "zone_branch_exists", lambda team, zone: False)
    monkeypatch.setattr(cl, "close_fixes", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "ask_review", Mock(), raising=False)
    monkeypatch.setattr(cl, "mark_approval_published", Mock())
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None), raising=False)
    monkeypatch.setattr(cl, "move_live_checkout", Mock())
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, m={"base": "main"}, integration="integration", zones={"app": [], "orc": ["."]}, notify=Mock(), c=lambda key, default: default)
    rec = {"change_id": "change", "zone": "app", "commit": "S1", "position": "landed0", "base": "base0", "changed": ["file"]}
    (tmp_path / cl.LANDING_FILE).write_text("{}")
    return SimpleNamespace(team=team, rec=rec)


@pytest.mark.parametrize("prior,ended,member_zones_only", [
    ({"zone": "lib", "change_id": "new-lib", "wos": []}, True, False),
    (None, False, False),
    ({"zone": "lib", "change_id": "old-lib", "wos": ["unrelated"]}, False, False),
    ({"zone": "lib", "change_id": "old-lib", "wos": ["wo-lib"]}, True, False),
    ({"zone": "lib", "change_id": "new-lib", "wos": []}, True, True),
], ids=["last-member", "member-missing", "older-squash", "request-line", "member-zones-only"])
def test_publish_landing_ends_completed_set(unit, tmp_path, monkeypatch, capsys, prior, ended, member_zones_only):
    state = tmp_path / "state"
    state.mkdir()
    team = setup.FakeTeam(cl, state)
    for name in ("root", "m", "integration", "zones", "notify", "c"):
        setattr(team, name, getattr(unit.team, name))
    named = "2026-01-01T00:00:00+00:00"
    monkeypatch.setattr(cl, "now", lambda: "2026-01-02T00:00:00+00:00")
    (state / cl.LANDING_FILE).write_text("{}")
    (state / cl.SETS_FILE).write_text(json.dumps({"bundle": {
        "members": [{"zone": "app", "wo": "wo-app"}, {"zone": "lib", "wo": "wo-lib"}],
        "named": named, "squashed": {"app": "old-app", "lib": "old-lib"}, "g4": {}}}))
    for wo, zone, hold in [("wo-app", "app", False), ("wo-lib", "lib", True)]:
        team.save_wo({"wo": wo, "zone": zone, "workspace": f"rwt-{wo}", "v55_set": "bundle", "hold": hold,
                      "partners": ["other"], "tree": str(tmp_path / "gone")})
    if member_zones_only:
        team.save_wo({"wo": "wo-extra", "zone": "app", "workspace": "rwt-wo-extra", "hold": True, "partners": ["lib"],
                      "tree": str(tmp_path / "gone")})
        team.save_wo({"wo": "wo-outside", "zone": "web", "workspace": "rwt-wo-outside", "partners": ["app"],
                      "tree": str(tmp_path / "gone")})
        team.save_wo({"wo": "wo-joined", "zone": "lib", "workspace": "rwt-wo-joined", "joined": "change",
                      "partners": ["app"],
                      "tree": str(tmp_path / "gone")})
        release = Mock(wraps=cl.release_set_folders)
        monkeypatch.setattr(cl, "release_set_folders", release)
    if prior:
        (state / cl.PUBLISHED_FILE).write_text(json.dumps({**prior, "time": named}) + "\n")
    cl.squash_wos.return_value = ["wo-app"]

    cl.publish_landing(team, "change", unit.rec, state, recheck=False, published="target")

    if member_zones_only:
        assert [record["wo"] for record in release.call_args.args[2]] == ["wo-app", "wo-extra", "wo-lib"]
    rows = [json.loads(line) for line in (state / cl.PUBLISHED_FILE).read_text().splitlines()]
    assert rows[-1]["change_id"] == "change" and rows[-1]["wos"] == ["wo-app"]
    assert ("bundle" not in json.loads((state / cl.SETS_FILE).read_text())) is ended
    assert ("set bundle: ended" in capsys.readouterr().out) is ended
    assert ("v55_set" not in team.wo("wo-app")) is ended
    assert ("v55_set" not in team.wo("wo-lib")) is ended
    assert team.wo("wo-lib")["hold"] is True

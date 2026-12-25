# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.testing import landing_folders
from dan.testing.landing_folders import exit_code, fault_lines, joined, remote_refs


@pytest.fixture
def zone_push_case(tmp_path, monkeypatch):
    return landing_folders.zone_push_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin")


@pytest.mark.parametrize("case,setting,named", [
    ("local-only", {"local_only": True}, "local_only"),
    ("none", {"heads_remote": "none"}, "heads_remote none"),
])
def test_zone_push_local_close(zone_push_case, capsys, case, setting, named):
    c = zone_push_case
    tip, retired = joined(c, capsys)
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    c.team.m.update(setting)
    assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app")) == 0
    output = capsys.readouterr().out
    assert [line for line in output.splitlines() if line.startswith("zone-push app: no remote")] == [
        f"zone-push app: no remote ({named}); local close on {tip}"]
    assert not c.team.wo_file("APP").exists()
    record = json.loads(retired.read_text())
    assert record["closed"]["joined"] == tip
    assert record["closed"]["zit"] == tip
    assert "closed APP:" in output
    assert not remote_refs(c) and not fault_lines(c)
    assert record["removed_by"] == "zone-push"
    assert not c.tree.exists()
    assert str(c.tree) not in c.git(c.repo, "worktree", "list", "--porcelain")
    assert not c.git(c.repo, "for-each-ref", "refs/heads/req/app/rwt-APP")


@pytest.mark.parametrize("case,prefix,key", [
    ("local-path", "zone-push-no-remote", None),
    ("file-url", "zone-push-no-remote", None),
    ("missing-named", "zone-push-unreachable ", "heads_remote nosuch"),
    ("missing-origin", "zone-push-unreachable ", "origin"),
])
def test_zone_push_without_checkpoint_remote(zone_push_case, capsys, case, prefix, key):
    c = zone_push_case
    tip, retired = joined(c, capsys)
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    if case in ("local-path", "file-url"):
        c.git(c.repo, "remote", "set-url", "backup", c.remote if case == "local-path" else c.remote.as_uri())
    if case == "missing-named":
        c.team.m["heads_remote"] = "nosuch"
    if case == "missing-origin":
        c.team.m.pop("heads_remote")
    assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app")) == 7
    output = capsys.readouterr().out
    assert not [line for line in output.splitlines() if line.startswith("zone-push app: no remote")]
    assert c.tree.exists() and c.team.wo_file("APP").exists() and not retired.exists()
    assert not remote_refs(c)
    faults = fault_lines(c)
    assert len(faults) == 1
    assert faults[0].reason.startswith(prefix)
    assert faults[0].tool == "creator"
    if key:
        assert faults[0].reason.startswith(f"zone-push-unreachable {key} zone/1.x/app {tip}")
        assert faults[0].reason.endswith(": no such remote")
        assert faults[0].reason in output
    else:
        assert "backup" in faults[0].reason

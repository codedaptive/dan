# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import dan.landing.folders.cleanup as cleanup
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.model.errors import GitError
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


@pytest.mark.parametrize("case,channel", [
    ("push-failure", "emit"), ("push-failure", "fault"),
    ("read-back-failure", "emit"), ("read-back-failure", "fault"),
    ("pushed", "emit"), ("kept", "emit"), ("kept", "fault"),
])
def test_zone_push_credentials(zone_push_case, capsys, monkeypatch, case, channel):
    c = zone_push_case
    tip, retired = joined(c, capsys)
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    remote = "https://user:token@host/x"
    if case != "kept":
        c.team.m["heads_remote"] = remote
        c.git(c.repo, "config", f"url.{c.remote}.insteadOf", remote)
    if case in ("push-failure", "read-back-failure"):
        def fail_git(*args, **kwargs):
            raise GitError("git failed", stderr=f"fatal: unable to access {remote}".encode())

        method = "push_ref" if case == "push-failure" else "remote_refs"
        monkeypatch.setattr(c.ports.git_history, method, fail_git)
    if case == "kept":
        def fail_remove(*args, **kwargs):
            raise OSError(f"cannot remove from {remote}")

        monkeypatch.setattr(cleanup, "request_worktree", fail_remove)
    result = exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app"))
    output = capsys.readouterr().out.splitlines()
    prefix = {"push-failure": "zone-push-unreachable ", "read-back-failure": "zone-push-read-back ",
              "pushed": "zone-push app: pushed ", "kept": "kept APP: "}[case]
    assert result == {"push-failure": 7, "read-back-failure": 7, "pushed": 0, "kept": 6}[case]
    if channel == "emit":
        line = next(line for line in output if line.startswith(prefix))
    else:
        faults = fault_lines(c)
        assert len(faults) == 1
        line = faults[0].reason
        assert line.startswith("zone-push-kept APP: " if case == "kept" else prefix)
    assert "https://host/x" in line
    assert "user:token" not in line and "token" not in line
    assert all("token" not in line for line in output)
    assert c.tree.exists() == (case != "pushed")
    assert retired.exists() == (case in ("pushed", "kept"))
    if case == "pushed":
        assert json.loads(retired.read_text())["closed"]["remote"] == "https://host/x"
        assert "token" not in retired.read_text()


@pytest.mark.parametrize("case,expected", [
    ("removal-exits", 6),
    ("no-guard-file", 0),
    ("read-back-mismatch", 7),
])
def test_zone_push_kept_reason_and_read_back(zone_push_case, capsys, monkeypatch, case, expected):
    c = zone_push_case
    tip, retired = joined(c, capsys)
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    held = "1111111111111111111111111111111111111111"
    if case == "removal-exits":
        monkeypatch.setattr(c.ports.history.wuji, "remove", lambda *a, **k: None)
    elif case == "no-guard-file":
        guard = Path(c.git(c.tree, "rev-parse", "--absolute-git-dir")) / "codeteam-test-guards.json"
        guard.unlink(missing_ok=True)
        assert not guard.exists()
    else:
        monkeypatch.setattr(c.ports.git_history, "remote_refs",
                            lambda repo, remote, patterns=(): {ref: held for ref in patterns})
    assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app")) == expected
    output = capsys.readouterr().out.splitlines()
    faults = fault_lines(c)
    if case == "removal-exits":
        line = next(line for line in output if line.startswith("kept APP: "))
        assert f"{c.tree} is still there; nothing recorded." in line and "(exit 5)" in line
        assert len(faults) == 1 and faults[0].reason.startswith("zone-push-kept APP: ")
        assert f"{c.tree} is still there; nothing recorded." in faults[0].reason
        assert "(exit 5)" in faults[0].reason
        assert c.tree.exists()
    elif case == "no-guard-file":
        assert not c.tree.exists() and json.loads(retired.read_text())["closed"]["joined"] == tip
        assert not faults
    else:
        assert c.tree.exists() and c.team.wo_file("APP").exists() and not retired.exists()
        assert len(faults) == 1 and faults[0].reason.startswith("zone-push-read-back ")
        assert all(value in faults[0].reason for value in ("backup", tip, held))

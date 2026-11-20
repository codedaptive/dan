"""Security findings survive request-folder retirement and publish on the next squash."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest


loader = importlib.machinery.SourceFileLoader(
    "cl_security_held", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class FakeTeam:
    wo_file = cl.Team.wo_file
    wo = cl.Team.wo
    save_wo = cl.Team.save_wo
    v55 = True
    manifest = "team.toml"

    def __init__(self, root):
        self.dir = self.root = root
        self.repo = root / "repo"
        self.zones = {"app": [], "web": []}
        self.notify = Mock()
        (root / "wo").mkdir()

    def c(self, key, default):
        return default


SECURITY = {"where": "src/a.py:12", "severity": 2, "owner": "app", "text": "secret exposed",
            "reason": "code-wrong", "kind": "security"}
SECOND = {"where": "src/b.py:4", "severity": 1, "owner": "app", "text": "unsafe input",
          "reason": "code-wrong", "kind": "security"}


@pytest.fixture
def unit(tmp_path, monkeypatch):
    team = FakeTeam(tmp_path)
    tree = tmp_path / "request"
    gitdir = tree / ".git"
    gitdir.mkdir(parents=True)
    rec = {"wo": "wo-one", "zone": "app", "tree": str(tree), "workspace": "ws-one", "joined": "earlier"}
    team.save_wo(rec)
    monkeypatch.setattr(cl, "now", lambda: "fixed-time")
    monkeypatch.setattr(cl, "git", lambda *args, **kwargs: SimpleNamespace(stdout=str(gitdir), returncode=0))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "Coord-" + zone)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(team=team, rec=rec, gitdir=gitdir, held=tmp_path / "security-held" / "app.jsonl")


def write_guard(unit, reviews):
    (unit.gitdir / "codeteam-test-guards.json").write_text(json.dumps({"reviews": reviews}))


def held_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def write_held(path, *findings):
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"wo": "wo-one", "zone": "app", "time": "fixed-time",
             **{key: value for key, value in finding.items() if key != "kind"}} for finding in findings]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return rows


def findings(team):
    path = team.dir / "findings" / "change.json"
    return json.loads(path.read_text()) if path.exists() else []


def test_hold_only_security_findings_from_all_reviews(unit):
    write_guard(unit, [{"review": "counted", "findings": [SECURITY, {"kind": "spec", "text": "other"}]},
                       {"review": "resume", "findings": [SECOND]}])
    cl.raise_security_findings(unit.team, unit.rec)
    assert held_rows(unit.held) == [
        {"wo": "wo-one", "zone": "app", "where": "src/a.py:12", "severity": 2, "owner": "app",
         "text": "secret exposed", "reason": "code-wrong", "time": "fixed-time"},
        {"wo": "wo-one", "zone": "app", "where": "src/b.py:4", "severity": 1, "owner": "app",
         "text": "unsafe input", "reason": "code-wrong", "time": "fixed-time"},
    ]
    notes = [call.args for call in unit.team.notify.call_args_list]
    assert len(notes) == 2
    for note, where, severity in zip(notes, ("src/a.py:12", "src/b.py:4"), ("2", "1")):
        assert note[:2] == ("orc", "NOTE")
        assert all(part in note[2] for part in ("SECURITY", "app", "wo wo-one", f"sev {severity}", where, "owner app"))


def test_git_file_resolves_the_worktree_guard(unit, monkeypatch):
    tree = unit.team.dir / "linked"
    tree.mkdir()
    (tree / ".git").write_text(f"gitdir: {unit.gitdir}\n")
    write_guard(unit, [{"findings": [SECURITY]}])
    unit.rec["tree"] = str(tree)
    cl.raise_security_findings(unit.team, unit.rec)
    assert held_rows(unit.held)[0]["where"] == "src/a.py:12"
    assert unit.team.notify.call_args.args[:2] == ("orc", "NOTE")


def test_hold_is_idempotent(unit):
    write_guard(unit, [{"findings": [SECURITY, SECOND]}])
    cl.raise_security_findings(unit.team, unit.rec)
    cl.raise_security_findings(unit.team, unit.rec)
    assert [row["where"] for row in held_rows(unit.held)] == ["src/a.py:12", "src/b.py:4"]


@pytest.mark.parametrize("guard", [None, "not json", "[]", '{"reviews": [null, 1]}',
                                   '{"reviews": [{"findings": [null, 1]}]}',
                                   '{"reviews": [{"findings": "bad"}]}'],
                         ids=["missing", "invalid-json", "list-root", "bad-reviews", "bad-findings", "findings-string"])
def test_hold_ignores_missing_or_malformed_guard(unit, guard):
    if guard is not None:
        (unit.gitdir / "codeteam-test-guards.json").write_text(guard)
    cl.raise_security_findings(unit.team, unit.rec)
    assert held_rows(unit.held) == []


@pytest.mark.parametrize("missing", ["tree", "git"])
def test_hold_ignores_missing_tree_or_git_marker(unit, missing):
    if missing == "tree":
        unit.rec["tree"] = str(unit.team.root / "absent")
    else:
        unit.gitdir.rmdir()
    cl.raise_security_findings(unit.team, unit.rec)
    assert held_rows(unit.held) == []
    unit.team.notify.assert_not_called()


def test_non_security_finding_sends_no_note(unit):
    write_guard(unit, [{"findings": [{"kind": "spec", "where": "a.py:1", "text": "wrong"}]}])
    cl.raise_security_findings(unit.team, unit.rec)
    unit.team.notify.assert_not_called()
    assert held_rows(unit.held) == []


def test_unjoined_finding_is_not_held_but_noted(unit):
    unit.rec.pop("joined")
    write_guard(unit, [{"findings": [SECURITY]}])
    cl.raise_security_findings(unit.team, unit.rec)
    assert not unit.held.exists()
    recipient, kind, text = unit.team.notify.call_args.args
    assert (recipient, kind) == ("orc", "NOTE")
    assert all(part in text for part in ("SECURITY", "app", "wo wo-one", "sev 2", "src/a.py:12", "owner app"))


def test_remove_joined_holds_before_folder_removal(unit, monkeypatch):
    write_guard(unit, [{"findings": [SECURITY]}])
    monkeypatch.setattr(cl, "uncommitted", lambda rec: "")
    def remove(repo, workspace, *, config):
        assert held_rows(unit.held)[0]["text"] == "secret exposed"
        assert unit.team.notify.call_args.args[:2] == ("orc", "NOTE")
        assert "src/a.py:12" in unit.team.notify.call_args.args[2]
    removed = Mock(side_effect=remove)
    monkeypatch.setattr(cl.codeteam_jj, "remove_folder", removed)
    cl.remove_joined(unit.team, "app", unit.team.dir / "config")
    removed.assert_called_once()
    assert unit.team.wo_file("wo-one").with_suffix(".retired.json").exists()


@pytest.mark.parametrize("joined", [True, False], ids=["joined", "unjoined"])
def test_folder_remove_raises_before_folder_removal(unit, monkeypatch, joined):
    if not joined:
        unit.rec.pop("joined")
        unit.team.save_wo(unit.rec)
    write_guard(unit, [{"findings": [SECURITY]}])
    monkeypatch.setattr(cl, "entry_path", lambda *args: None)
    monkeypatch.setattr(cl, "jj_config", lambda team: team.dir / "config")
    def remove(repo, workspace, *, config):
        if joined:
            assert held_rows(unit.held)[0]["text"] == "secret exposed"
        else:
            assert not unit.held.exists()
        recipient, kind, text = unit.team.notify.call_args.args
        assert (recipient, kind) == ("orc", "NOTE")
        assert all(part in text for part in ("SECURITY", "app", "wo wo-one", "sev 2", "src/a.py:12", "owner app"))
    removed = Mock(side_effect=remove)
    monkeypatch.setattr(cl.codeteam_jj, "remove_folder", removed)
    cl.cmd_folder_remove(unit.team, SimpleNamespace(wo="wo-one", force=True))
    removed.assert_called_once()
    assert unit.team.wo_file("wo-one").with_suffix(".retired.json").exists()


def test_wo_retire_notes_before_git_worktree_removal_without_holding(unit, monkeypatch):
    unit.rec.pop("workspace")
    unit.rec.pop("joined")
    unit.team.save_wo(unit.rec)
    write_guard(unit, [{"findings": [SECURITY]}])
    monkeypatch.setattr(cl, "entry_path", lambda *args: None)
    def git(cwd, *args, **kwargs):
        if args[:2] == ("worktree", "remove"):
            recipient, kind, text = unit.team.notify.call_args.args
            assert (recipient, kind) == ("orc", "NOTE")
            assert all(part in text for part in ("SECURITY", "app", "wo wo-one", "sev 2", "src/a.py:12", "owner app"))
            assert not unit.held.exists()
        stdout = str(unit.gitdir) if "--git-dir" in args else ""
        return SimpleNamespace(stdout=stdout, stderr="", returncode=0)
    monkeypatch.setattr(cl, "git", Mock(side_effect=git))
    cl.cmd_wo_retire(unit.team, SimpleNamespace(wo="wo-one", force=True, reason=None))
    assert any(call.args[1:3] == ("worktree", "remove") for call in cl.git.call_args_list)
    assert unit.team.wo_file("wo-one").with_suffix(".retired.json").exists()


def test_no_held_file_does_not_construct_findings_lock(unit, monkeypatch):
    lock = Mock(side_effect=AssertionError("lock must not be constructed"))
    monkeypatch.setattr(cl, "FindingsLock", lock)
    cl.file_held_findings(unit.team, "app", "change", "target")
    lock.assert_not_called()
    assert not (unit.team.dir / "findings").exists()


def test_file_held_finding_records_and_requests_fix_forward(unit):
    write_held(unit.held, SECURITY)
    other = unit.team.dir / "security-held" / "web.jsonl"
    other.write_text('{"zone":"web"}\n')
    cl.file_held_findings(unit.team, "app", "change", "target")
    rows = findings(unit.team)
    assert len(rows) == 1
    row = rows[0]
    assert {k: row[k] for k in ("id", "kind", "zone", "where", "severity", "what", "by", "change_id", "commit", "state")} == {
        "id": "change#1", "kind": "security", "zone": "app", "where": "src/a.py:12", "severity": 2,
        "what": "secret exposed", "by": "change-reviewer on wo-one", "change_id": "change", "commit": "target", "state": "open"}
    requests = [call.args for call in unit.team.notify.call_args_list if call.args[1] == "REQUEST"]
    assert len(requests) == 1
    assert requests[0][0] == "Coord-app"
    assert all(text in requests[0][2] for text in ("FIX-FORWARD", "app", "squash app --fixes change#1"))
    assert held_rows(unit.held) == []
    assert other.read_text() == '{"zone":"web"}\n'


def test_failed_filing_stays_held_while_other_lines_file(unit, monkeypatch, capsys):
    original = write_held(unit.held, SECURITY, SECOND)
    real_route = cl.security_fix_forward
    def route(team, finding, about, fix):
        if finding["where"] == "src/a.py:12":
            raise OSError("filing failed")
        return real_route(team, finding, about, fix)
    monkeypatch.setattr(cl, "security_fix_forward", route)
    cl.file_held_findings(unit.team, "app", "change", "target")
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 1 and "filing failed" in errors[0]
    assert held_rows(unit.held) == [original[0]]
    assert [(row["where"], row["what"]) for row in findings(unit.team) if row["state"] == "open"] == [
        ("src/b.py:4", "unsafe input"),
    ]
    assert any(call.args[1] == "REQUEST" and "src/b.py:4" in call.args[2]
               for call in unit.team.notify.call_args_list)


@pytest.fixture
def publish(unit, monkeypatch):
    class PublishRefused(Exception):
        pass
    class JjError(Exception):
        pass
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(publish=Mock(return_value="target"),
                                                           PublishRefused=PublishRefused, JjError=JjError))
    monkeypatch.setattr(cl, "recorded_positions", lambda path: {"refs/heads/main": "base"})
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "reach", lambda *args, **kwargs: [])
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "web"])
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl, "close_fixes", Mock(return_value=[]))
    monkeypatch.setattr(cl, "ask_review", Mock())
    unit.team.m = {"base": "main"}
    unit.team.integration = "integration"
    (unit.team.dir / cl.LANDING_FILE).write_text("{}")
    unit.change = {"change_id": "change", "zone": "app", "base": "base0", "changed": ["file"]}
    return unit


def test_publish_files_zone_held_after_closing_fixes(publish):
    write_held(publish.held, SECURITY)
    def close(team, change):
        assert held_rows(publish.held)
        assert json.loads((team.dir / cl.PUBLISHED_FILE).read_text())["commit"] == "target"
        return []
    cl.close_fixes.side_effect = close
    cl.publish_landing(publish.team, "change", publish.change, publish.team.dir, publish.team.dir)
    assert findings(publish.team)[0]["commit"] == "target"
    assert findings(publish.team)[0]["where"] == "src/a.py:12"
    assert held_rows(publish.held) == []


def test_publish_stands_when_held_filing_raises(publish, monkeypatch, capsys):
    write_held(publish.held, SECURITY)
    def fail(*args):
        raise OSError("held filing failed")
    monkeypatch.setattr(cl, "file_held_findings", fail, raising=False)
    cl.publish_landing(publish.team, "change", publish.change, publish.team.dir, publish.team.dir)
    assert "held filing failed" in capsys.readouterr().err
    assert json.loads((publish.team.dir / cl.PUBLISHED_FILE).read_text())["commit"] == "target"
    assert len(held_rows(publish.held)) == 1
    cl.move_zones_onto.assert_called_once()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

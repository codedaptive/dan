import json
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.approval.storage import save_approval
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.landing.landing.verdict import cmd_land_verdict
from dan.landing.positions.guard import record_positions
from dan.landing.records.evidence import add_evidence
from dan.landing.publication.journal import save_unfinished_members
from dan.landing.publication.reader import publication_reader
from dan.testing.landing_folders import exit_code, fault_lines, joined
from test_land_zone_push import zone_push_case
from test_landing_backout_record import _batch, _git


@pytest.mark.parametrize("outcome", ["landed", "published", "failed", "origin-lag", "legacy-bookkeeping", "landed-marker"])
def test_landing_request_observation(tmp_path, monkeypatch, outcome):
    monkeypatch.setenv("HOME", str(tmp_path))
    ports, team, repo, folder, waiting, _ = _batch(tmp_path, monkeypatch, 0, jin=False)
    integration = team.root / "jj-integration"
    _git(repo, "worktree", "move", str(folder), str(integration))
    _git(repo, "config", "codeteam.publishPush", "false")
    team.m["local_only"] = outcome != "origin-lag"
    team.local_only = outcome != "origin-lag"
    if outcome == "origin-lag":
        remote = tmp_path / "origin.git"
        _git(tmp_path, "init", "--bare", str(remote))
        _git(repo, "remote", "add", "origin", str(remote))
        _git(repo, "push", "origin", "main")
    team.cfg["notify"] = "true"
    ports.home = tmp_path / "home"
    base = _git(repo, "rev-parse", "main")
    _git(repo, "checkout", "-b", "source")
    (repo / "A").write_text("changed content\n")
    _git(repo, "add", "A")
    _git(repo, "commit", "-m", "request work\n\nWuji-Request: rwt-work")
    source = _git(repo, "rev-parse", "HEAD")
    tree = _git(repo, "rev-parse", "HEAD^{tree}")
    change = "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"
    squash = _git(repo, "commit-tree", tree, "-p", base, "-m",
                  f"zone squash\n\nWuji-Change-Id: {change}\nWuji-Zone: A\nWuji-Squash-Of: {source}")
    _git(repo, "update-ref", "refs/wuji/squash/A", squash)
    ensure_ccwuji_repo(ports, team)
    save_approval(ports, team, "A", squash, "review", None)
    add_evidence(ports, team, "approval", squash)
    assert ports.history.land(repo, integration, team.integration, squash, "land zone A").landed
    landed = _git(repo, "rev-parse", "refs/heads/integration")
    record_positions(ports, team, {"refs/heads/main": base, "refs/heads/integration": landed}, "land-change")
    pending = {"base": base, "position": landed, "change_id": change,
               "commit": squash, "zone": "A", "changed": ["A"], "time": "then"}
    if outcome == "legacy-bookkeeping":
        waiting.unlink()
        save_unfinished_members(ports, team, pending, [pending], {})
        assert json.loads(waiting.read_text()) == {**pending, "review_commit": squash}
    else:
        waiting.write_text(json.dumps(pending))
    request = {"wo": "work", "zone": "A", "workspace": "rwt-work", "joined": "then"}
    if outcome == "landed-marker":
        request.update(landed_commit=landed, landed_base=base, landed_at="then")
    team.save_wo(request)
    record_path = team.wo_file("work").with_suffix(
        ".landed.json" if outcome == "landed-marker" else ".retired.json"
    )
    team.wo_file("work").rename(record_path)

    assert landed != base
    assert _git(repo, "rev-parse", "refs/heads/main") == base
    assert "published" not in json.loads(record_path.read_text())
    reader = publication_reader(ports.files, team.root)
    assert reader.observe("A", "work") is None
    if outcome == "landed":
        team.save_wo({"wo": "open", "zone": "A"})
        team.wo_file("unreadable").mkdir()
        team.wo_file("invalid").write_text("{invalid json")
        assert reader.observe("A", "open") is None
        assert reader.observe("A", "unreadable") is None
        assert reader.observe("A", "invalid") is None
        return

    verdict = "fail" if outcome == "failed" else "pass"
    if outcome == "origin-lag":
        publish = Mock(wraps=ports.history.publish)
        monkeypatch.setattr(ports.history, "publish", publish)
        assert exit_code(cmd_land_verdict, ports, team,
                         SimpleNamespace(change=None, verdict="pass", failure=None)) == 1
        assert _git(repo, "rev-parse", "refs/heads/main") == landed
        assert _git(remote, "rev-parse", "refs/heads/main") == base
        assert waiting.exists()
        assert json.loads(waiting.read_text())["g7_tested"] == landed
        assert "published" not in json.loads(record_path.read_text())
        assert reader.observe("A", "work") is None
        fetch = subprocess.run(
            ["git", "-C", str(remote), "fetch", str(repo), "refs/heads/main:refs/heads/main"],
            capture_output=True, text=True, check=False,
        )
        assert fetch.returncode == 0, fetch.stderr
        assert _git(remote, "rev-parse", "refs/heads/main") == landed
    failures = None
    if outcome == "failed":
        rec = json.loads(waiting.read_text())
        rec["g7_failures"] = [{"step": "tests A", "check": None, "tests": ["A:1 broken"]}]
        waiting.write_text(json.dumps(rec))
        failures = ["A:1 broken"]
    assert exit_code(cmd_land_verdict, ports, team,
                     SimpleNamespace(change=None, verdict=verdict, failure=failures)) == 0
    record = json.loads(record_path.read_text())
    positions = json.loads((team.dir / "v55-positions.json").read_text())["refs"]
    approval = team.dir / "approvals" / f"{squash}.json"
    assert not waiting.exists()
    if outcome in ("published", "origin-lag", "legacy-bookkeeping", "landed-marker"):
        if outcome == "landed-marker":
            assert record_path.exists()
            assert not team.wo_file("work").exists()
            assert not team.wo_file("work").with_suffix(".retired.json").exists()
            assert {key: record[key] for key in request} == request
        if outcome == "origin-lag":
            assert publish.call_count == 1
        target = _git(repo, "rev-parse", "refs/heads/main")
        assert target == landed
        assert positions["refs/heads/main"] == landed
        assert positions["refs/heads/integration"] == landed
        assert json.loads(approval.read_text())["published"] is True
        assert "published" in record
        assert record["published"].get("commit") == target
        assert record["published"].get("change_id") == change
        assert record["published"].get("time")
        assert record["published"].get("read_back") == ("remote" if outcome == "origin-lag" else "local")
        assert {key: record["published"][key] for key in ("state", "step", "reason")} == {
            "state": "published", "step": None, "reason": None,
        }
        assert reader.observe("A", "work") == ("published", None, None)
    else:
        assert _git(repo, "rev-parse", "refs/heads/main") == base
        assert _git(repo, "rev-parse", "refs/heads/integration") == base
        assert positions["refs/heads/main"] == base
        assert positions["refs/heads/integration"] == base
        assert not approval.exists()
        faults = fault_lines(SimpleNamespace(ports=ports))
        assert len(faults) == 1
        assert faults[0].tool
        assert "A:1 broken" in faults[0].reason
        assert "published" not in record
        assert "landed_commit" not in record and "landed_at" not in record
        assert record["failure"] == {
            "state": "failed", "step": "combined-tests",
            "reason": f"{change} failed: A:1 broken; it comes back to the zone with the same change ID to fix and squash again",
            "evidence": ["A:1 broken"],
        }
        assert reader.observe("A", "work") == (
            "failed", "combined-tests",
            f"{change} failed: A:1 broken; it comes back to the zone with the same change ID to fix and squash again",
        )


@pytest.mark.parametrize("case", ["read-back-mismatch"])
def test_zone_push_pending_observation(zone_push_case, capsys, case):
    c = zone_push_case
    tip, retired = joined(c, capsys)
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    hook = c.remote / "hooks/post-receive"
    hook.write_text('#!/bin/sh\nwhile read old new ref; do git update-ref "$ref" "${new}^"; done\n')
    hook.chmod(0o755)

    assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app")) == 7
    assert not retired.exists()
    record = json.loads(c.team.wo_file("APP").read_text())
    assert record.get("joined")
    assert "push_pending" in record
    assert record["push_pending"] == {
        "state": "push-pending", "step": None, "reason": None, "commit": tip,
    }
    assert "published" not in record
    assert publication_reader(c.ports.files, c.team.root).observe("app", "APP") == (
        "push-pending", None, None,
    )

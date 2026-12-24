# codechi:test zit
"""Each published change owns its fixes even when the batch shares one target."""

import json

import pytest

from dan.testing.landing_folders import landing_case  # noqa: F401
from dan.landing.land_files import FIXES_FILE
from dan.landing.publication import followups
from dan.landing.review.closure import close_fixes
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.wujiflow import fake_workflow
from dan.wujiflow.api import Workflow


@pytest.fixture
def findings(landing_case):
    ports, team = landing_case
    path = team.dir / "findings/f.json"
    ports.files.ensure_folder(path.parent)
    team.save_record(path, [{"id": f"f#{i}", "state": "open"} for i in range(1, 31)])
    return path


def test_batch_members_close_their_own_fixes(landing_case, findings):
    ports, team = landing_case
    path = team.dir / FIXES_FILE
    first = [f"f#{i}" for i in range(1, 29)]
    second = ["f#29", "f#30"]
    team.save_record(path, {"nvzyzzps": first, "commit/97d9c5d0ac": first, "commit/orc": second})
    assert close_fixes(ports, team, "nvzyzzps", "3c12b8732a", "moved") == first
    assert json.loads(ports.files.read_text(path)) == {"commit/orc": second}
    assert close_fixes(ports, team, "upvypwnt", "3c12b8732a", "orc") == second
    assert json.loads(ports.files.read_text(path)) == {}
    rows = json.loads(ports.files.read_text(findings))
    assert [row["fixed_by"] for row in rows if row["state"] == "closed"] == ["nvzyzzps"] * 28 + ["upvypwnt"] * 2


@pytest.mark.parametrize(
    "record",
    [
        {"change": ["f#1"], "commit/ready": ["f#1"]},
        {"change": ["f#1"]},
        {"commit/published": ["f#1"]},
        {"change": ["f#1"], "commit/published": ["f#1"]},
    ],
    ids=["moved-after-ready", "change-only", "commit-only", "both-keys"],
)
def test_published_squash_closes_once_by_change(landing_case, findings, record):
    ports, team = landing_case
    path = team.dir / FIXES_FILE
    team.save_record(path, record)
    assert close_fixes(ports, team, "change", "batch-tip", "published") == ["f#1"]
    assert json.loads(ports.files.read_text(findings))[0]["fixed_by"] == "change"
    assert json.loads(ports.files.read_text(path)) == {}


def test_unpublished_rework_stays_open_on_retry(landing_case, findings):
    ports, team = landing_case
    path = team.dir / FIXES_FILE
    team.save_record(path, {"A": ["f#1", "f#2"], "commit/first": ["f#1"], "commit/later": ["f#1", "f#2"]})
    assert close_fixes(ports, team, "A", "batch-tip", "first") == ["f#1"]
    assert close_fixes(ports, team, "A", "next-tip", "first") == []
    assert json.loads(ports.files.read_text(findings))[1]["state"] == "open"
    assert json.loads(ports.files.read_text(path))["A"] == ["f#2"]


@pytest.fixture
def commit_only(landing_case):
    ports, team = landing_case
    ports.history = fake_workflow(Workflow, team.repo)
    ready = ports.history.git.commit(team.repo, "ready\n\nWuji-Change-Id: nvzyzzps", allow_empty=True)
    other = ports.history.git.commit(team.repo, "other\n\nWuji-Change-Id: upvypwnt", allow_empty=True)
    path = team.dir / FIXES_FILE
    team.save_record(path, {f"commit/{ready}": ["f#1"], f"commit/{other}": ["f#2"]})
    return path, other


def test_moved_commit_only_uses_original_change_trailer(landing_case, findings, commit_only):
    ports, team = landing_case
    path, other = commit_only
    assert close_fixes(ports, team, "nvzyzzps", "tip", "moved") == ["f#1"]
    assert json.loads(ports.files.read_text(path)) == {f"commit/{other}": ["f#2"]}


def test_commit_only_retry_requires_a_published_change(landing_case, commit_only):
    ports, team = landing_case
    row = {"change_id": "nvzyzzps", "landed": "landed", "commit": "tip"}
    ports.files.write_text(team.dir / PUBLISHED_FILE, json.dumps(row) + "\n")
    assert followups._leftovers(ports, team, "next") == [row]


def test_retry_uses_member_squash_from_landed_merge(landing_case, monkeypatch):
    ports, team = landing_case
    team.save_record(team.dir / FIXES_FILE, {"first": ["f#1"], "waiting": ["f#2"]})
    ports.files.write_text(team.dir / PUBLISHED_FILE, '{"change_id":"first","landed":"merge","commit":"tip"}\n')
    headers = {"merge": (["base", "one"], ["land first"]), "one": (["base"], ["Wuji-Change-Id: first"])}
    monkeypatch.setattr(followups, "commit_header", lambda p, repo, rev: headers[rev])
    calls = []

    def close(p, t, change, target, squash):
        calls.append((change, target, squash))
        return []

    monkeypatch.setattr(followups, "close_fixes", close)
    followups.close_published_fixes(ports, team, "second", "tip", "two")
    assert calls == [("second", "tip", "two"), ("first", "tip", "one")]

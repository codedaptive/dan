"""Exercise sent-back round records through the real findings commands."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)


@pytest.fixture
def team():
    with tempfile.TemporaryDirectory(prefix="sent-back-rounds-zit-", dir=ROOT) as folder:
        root = Path(folder)
        home = root / "home"
        home.mkdir()
        repo = root / "repo"
        repo.mkdir()
        land = root / "team" / "land"
        records = land / "sent-back"
        records.mkdir(parents=True)
        manifest = root / "fixture.toml"
        manifest.write_text(
            f'repo = {json.dumps(str(repo))}\n'
            f'worktree_root = {json.dumps(str(root / "team"))}\n'
            '[[lanes]]\nname = "app"\npath = "app"\n'
            '[land]\nv55 = true\nnotify = "true"\n'
        )
        yield SimpleNamespace(root=root, land=land, records=records, manifest=manifest, env={
            "PATH": os.environ.get("PATH", os.defpath), "HOME": str(home),
            "TMPDIR": str(root), "LC_ALL": "C", "XDG_CONFIG_HOME": str(home / ".config"),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "PYTHONDONTWRITEBYTECODE": "1",
        })


def cli(team, *args):
    result = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "codeteam-land"), str(team.manifest), *args],
        cwd=team.root, env=team.env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


def write_rounds(team):
    (team.records / "alpha.json").write_text(json.dumps({
        "change_id": "alpha", "commit_id": "second", "zone": "app",
        "time": "2026-11-16T10:00:00-06:00", "previous_approval": None,
        "findings": [{"where": "c.py:3", "severity": 3, "what": "third"}],
        "earlier": [{"commit_id": "first", "zone": "cli",
                     "time": "2026-11-16T09:00:00-06:00", "previous_approval": None,
                     "findings": [{"where": "a.py:1", "severity": 1, "what": "first"},
                                  {"where": "b.py:2", "severity": 2, "what": "second"}]}],
    }))


def test_findings_count_counts_both_rounds(team):
    write_rounds(team)
    result = cli(team, "findings-count", "--json")
    assert result["sent_back"] == 3
    assert result["total"] == 3


def test_findings_count_filters_each_round_by_zone_and_time(team):
    write_rounds(team)
    assert cli(team, "findings-count", "--json", "--zone", "cli")["sent_back"] == 2
    assert cli(team, "findings-count", "--json", "--until", "2026-11-16T09:30:00-06:00")["sent_back"] == 2
    result = cli(team, "findings-count", "--json", "--zone", "cli", "--until", "2026-11-16T09:30:00-06:00")
    assert result["sent_back"] == 2
    assert result["total"] == 2


def test_approval_after_both_rounds_hides_findings(team):
    write_rounds(team)
    approvals = team.land / "approvals"
    approvals.mkdir()
    (approvals / "alpha.json").write_text(json.dumps({"approved": "2026-11-16T11:00:00-06:00"}))
    assert cli(team, "findings", "--json")["sent_back"] == []


def test_legacy_single_round_still_counts(team):
    (team.records / "legacy.json").write_text(json.dumps({
        "change_id": "legacy", "commit_id": "old", "zone": "app",
        "time": "2026-11-16T09:00:00-06:00", "previous_approval": None,
        "findings": [{"where": "old.py:1", "severity": 2, "what": "old finding"}],
    }))
    result = cli(team, "findings-count", "--json")
    assert result["sent_back"] == 1
    assert result["total"] == 1

"""Join the real findings CLI, v55 sent-back reader and records on disk."""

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
    reason="repo integration group only",
)
_GOOD_LINE = (
    "sent-back zeta at 0123456789ab  sev 2  zone app  app/file.py:7: keep this finding\n"
)


def _record(change="zeta", zone="app"):
    return {
        "change_id": change,
        "commit_id": "0123456789abcdef",
        "zone": zone,
        "findings": [{"where": "app/file.py:7", "severity": 2, "what": "keep this finding"}],
        "time": "2026-11-14T10:00:00-06:00",
    }


@pytest.fixture
def findings_team():
    with tempfile.TemporaryDirectory(prefix="findings-cli-rit-", dir=ROOT) as folder:
        root = Path(folder)
        home = root / "home"
        home.mkdir()
        repo = root / "repo"
        repo.mkdir()
        team = root / "team"
        records = team / "land" / "sent-back"
        records.mkdir(parents=True)
        (records / "a-good.json").write_text(json.dumps(_record()))
        manifest = root / "fixture.toml"
        manifest.write_text(
            f'repo = {json.dumps(str(repo))}\n'
            f'worktree_root = {json.dumps(str(team))}\n'
            '[[lanes]]\nname = "app"\npath = "app"\n'
            '[land]\nv55 = true\nnotify = "true"\n'
        )
        yield SimpleNamespace(
            root=root, records=records, manifest=manifest,
            env={
                "PATH": os.environ.get("PATH", os.defpath),
                "HOME": str(home), "TMPDIR": str(root), "LC_ALL": "C",
                "XDG_CONFIG_HOME": str(home / ".config"),
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )


def _findings(team, *args):
    result = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "codeteam-land"),
         str(team.manifest), "findings", *args],
        cwd=team.root, env=team.env, stdin=subprocess.DEVNULL,
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == ""
    return result.stdout


def test_findings_cli_skips_array_beside_real_good_record(findings_team) -> None:
    (findings_team.records / "bad.json").write_text("[]")

    assert _findings(findings_team) == _GOOD_LINE


def test_findings_cli_skips_record_without_findings(findings_team) -> None:
    (findings_team.records / "bad.json").write_text(json.dumps({
        "change_id": "bad", "commit_id": "fedcba9876543210", "zone": "app",
    }))

    assert _findings(findings_team) == _GOOD_LINE


@pytest.mark.parametrize("json_output", [False, True], ids=["text", "json"])
def test_findings_cli_skips_finding_without_what(findings_team, json_output: bool) -> None:
    malformed = _record("bad")
    del malformed["findings"][0]["what"]
    (findings_team.records / "bad.json").write_text(json.dumps(malformed))

    if not json_output:
        assert _findings(findings_team) == _GOOD_LINE
        return
    assert json.loads(_findings(findings_team, "--json")) == {
        "findings": [],
        "sent_back": [{
            "change_id": "zeta", "commit_id": "0123456789abcdef", "zone": "app",
            "where": "app/file.py:7", "severity": 2, "what": "keep this finding",
            "time": "2026-11-14T10:00:00-06:00",
        }],
    }


def test_findings_cli_skips_null_change_and_sorts_good_records(findings_team) -> None:
    malformed = _record()
    malformed["change_id"] = None
    (findings_team.records / "bad.json").write_text(json.dumps(malformed))
    # Filename order is deliberately opposite to change-ID order.
    (findings_team.records / "z-good.json").write_text(json.dumps(_record("alpha")))

    assert _findings(findings_team) == (
        "sent-back alpha at 0123456789ab  sev 2  zone app  app/file.py:7: keep this finding\n"
        "sent-back zeta at 0123456789ab  sev 2  zone app  app/file.py:7: keep this finding\n"
    )


def test_findings_cli_zone_filter_skips_same_zone_malformed_record(findings_team) -> None:
    malformed = _record("bad")
    del malformed["findings"]
    (findings_team.records / "bad.json").write_text(json.dumps(malformed))
    (findings_team.records / "other.json").write_text(json.dumps(_record("other", "lib")))

    assert _findings(findings_team, "--zone", "app") == _GOOD_LINE


def test_findings_cli_skips_directory_named_json_beside_real_good_record(findings_team) -> None:
    (findings_team.records / "x.json").mkdir()

    assert _findings(findings_team) == _GOOD_LINE

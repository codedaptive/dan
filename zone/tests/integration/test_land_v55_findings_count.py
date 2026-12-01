"""Exercise findings-count against real fixture records and the CLI."""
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


@pytest.fixture
def findings_team():
    with tempfile.TemporaryDirectory(prefix="findings-count-zit-", dir=ROOT) as folder:
        root = Path(folder)
        home = root / "home"
        home.mkdir()
        repo = root / "repo"
        repo.mkdir()
        team = root / "team"
        land = team / "land"
        findings = land / "findings"
        findings.mkdir(parents=True)
        (findings / "f.json").write_text(json.dumps([
            {"kind": "comment", "by": "Kong", "what": "Reason: comment-false. x", "zone": "app", "time": "2026-11-16T11:40:00-06:00"},
            {"kind": "test", "by": "Nagatha", "what": "no tag", "zone": "app", "time": "2026-11-16T11:50:00-06:00"},
            {"kind": "comment", "by": "Kong", "what": "Reason: code-wrong. y", "zone": "cli", "time": "2026-11-16T10:00:00-06:00"},
        ]))
        sent = land / "sent-back"
        sent.mkdir()
        (sent / "a.json").write_text(json.dumps({"change_id": "a", "commit_id": "c", "zone": "app", "time": "2026-11-16T09:00:00-06:00", "findings": [{"where": "a.py:1", "severity": 3, "what": "Reason: comment-false. z"}]}))
        manifest = root / "fixture.toml"
        manifest.write_text(
            f'repo = {json.dumps(str(repo))}\n'
            f'worktree_root = {json.dumps(str(team))}\n'
            '[[lanes]]\nname = "app"\npath = "app"\n'
            '[land]\nv55 = true\nnotify = "true"\n'
        )
        yield SimpleNamespace(root=root, land=land, manifest=manifest, env={
            "PATH": os.environ.get("PATH", os.defpath), "HOME": str(home),
            "TMPDIR": str(root), "LC_ALL": "C", "XDG_CONFIG_HOME": str(home / ".config"),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "PYTHONDONTWRITEBYTECODE": "1",
        })


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


@pytest.mark.parametrize("ccjin", [False, True], ids=["non-ccjin", "ccjin"])
@pytest.mark.parametrize("options,expected", [
    ([], "findings 4: land/findings 3, sent-back 1\n"
         "by kind: comment 2, (none) 1, test 1\n"
         "by Reason: comment-false 2, (none) 1, code-wrong 1\n"
         "by raiser: Kong 3, Nagatha 1\n"),
    (["--json"], '{\n "total": 4,\n "findings": 3,\n "sent_back": 1,\n'
         ' "kind": {\n  "comment": 2,\n  "(none)": 1,\n  "test": 1\n },\n'
         ' "reason": {\n  "comment-false": 2,\n  "(none)": 1,\n  "code-wrong": 1\n },\n'
         ' "by": {\n  "Kong": 3,\n  "Nagatha": 1\n }\n}\n'),
    (["--until", "2026-11-16T11:46-06:00"],
         "findings 3: land/findings 2, sent-back 1\n"
         "by kind: comment 2, (none) 1\n"
         "by Reason: comment-false 2, code-wrong 1\n"
         "by raiser: Kong 3\n"),
], ids=["text", "json", "until"])
def test_cli_output_and_no_land_writes(findings_team, options, expected, ccjin):
    if ccjin:
        with findings_team.manifest.open("a") as manifest:
            manifest.write('root_files = ["jin.toml"]\n')
        count = 2 if "--until" in options else 3
        if "--json" in options:
            value = json.loads(expected)
            value["receipt"] = {"(not given)": count}
            expected = json.dumps(value, indent=1) + "\n"
        else:
            expected += f"by receipt: (not given) {count}\n"
    before = snapshot(findings_team.land)
    for name in ("queue", "reviews", "wo"):
        assert not (findings_team.land / name).exists()
    result = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "codeteam-land"), str(findings_team.manifest),
         "findings-count", *options],
        cwd=findings_team.root, env=findings_team.env, stdin=subprocess.DEVNULL,
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == ""
    assert result.stdout == expected
    assert snapshot(findings_team.land) == before
    for name in ("queue", "reviews", "wo"):
        assert not (findings_team.land / name).exists()

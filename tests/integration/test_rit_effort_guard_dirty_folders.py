# codechi:test rit
"""RIT joining Hooks lead_start_gate, Shared dirty_folders and Land publication_reader."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from dan.paths.env_name import env_name

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "published,leftover,denied",
    [(False, True, False), (True, True, True), (True, False, False)],
    ids=["marker-only-allows", "published-owner-folder-denies", "removed-folder-allows"],
)
def test_hook_entry_joins_real_dirty_folders(
    tmp_path: Path, published: bool, leftover: bool, denied: bool
) -> None:
    with tempfile.TemporaryDirectory(dir=tmp_path) as temporary:
        isolated = Path(temporary).resolve()
        home = isolated / "home"
        team = isolated / "throwaway team"
        tree = team / "wo" / "hooks" / "finished-request"
        records = team / "land" / "wo"
        checkout = team / "workcrews" / "hooks" / "checkout"
        notifications = isolated / "notification transport"
        notify = notifications / "v2" / "bin" / "codeteam2"
        notify.parent.mkdir(parents=True)
        notify.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        notify.chmod(0o755)
        records.mkdir(parents=True)
        checkout.mkdir(parents=True)
        (home / "tmp").mkdir(parents=True)
        if leftover:
            tree.mkdir(parents=True)
        record: dict[str, object] = {
            "wo": "finished-request", "zone": "hooks", "tree": str(tree), "joined": "fixture-joined"
        }
        if published:
            record["published"] = {
                "state": "published", "step": None, "reason": None,
                "commit": "a" * 40, "change_id": "b" * 32, "time": "fixture-published", "read_back": "local",
            }
        (records / "finished-request.landed.json").write_text(json.dumps(record), encoding="utf-8")
        manifest = team / "fixture.toml"
        manifest.write_text(
            'product = "effort-guard-fixture"\nlocal_only = true\n'
            f'worktree_root = {json.dumps(str(team))}\n', encoding="utf-8"
        )
        env = {
            "PATH": os.environ.get("PATH", os.defpath),
            "HOME": str(home),
            "TMPDIR": str(home / "tmp"),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_STATE_HOME": str(home / "state"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "PYTHONPATH": str(ROOT / "lib"),
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            env_name("CODETEAM_HOME"): str(notifications),
            env_name("CODETEAM_SWT"): str(checkout),
            env_name("CODETEAM_MANIFEST"): str(manifest),
            env_name("CODETEAM_SESSION"): "Coord-Fixture",
            env_name("CODETEAM_ZONE"): "hooks",
        }
        event = {"tool_name": "Agent", "tool_input": {
            "subagent_type": "request-lead", "description": "A fixture request", "prompt": "Fixture only"
        }, "cwd": str(checkout)}
        result = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "hook-agent-effort-guard.py")],
            input=json.dumps(event), cwd=checkout, env=env, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr or result.stdout
        if denied:
            assert result.stderr == ""
            decision = json.loads(result.stdout)["hookSpecificOutput"]
            assert decision["hookEventName"] == "PreToolUse"
            assert decision["permissionDecision"] == "deny"
            reason = decision["permissionDecisionReason"]
            cleanup = next(line for line in reason.splitlines() if str(tree) in line)
            assert "on-disk-after-landed" in cleanup
            assert "make zone-clean" in cleanup
        else:
            assert result.stdout == ""
            if leftover:
                assert str(tree) in result.stderr
                assert "on-disk-after-landed" in result.stderr
                assert "make zone-clean" not in result.stderr
            else:
                assert result.stderr == ""

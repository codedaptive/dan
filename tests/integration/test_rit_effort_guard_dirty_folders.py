# codechi:test rit
"""RIT: the hook entry joins hooks.lead_start_gate with shared dirty_folders."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from dan.paths.env_name import env_name

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("leftover", [True, False], ids=["landed-folder-denies", "removed-folder-allows"])
def test_hook_entry_joins_real_dirty_folders(tmp_path: Path, leftover: bool) -> None:
    with tempfile.TemporaryDirectory(dir=tmp_path) as temporary:
        isolated = Path(temporary).resolve()
        home = isolated / "home"
        team = isolated / "throwaway team"
        tree = team / "wo" / "hooks" / "finished-request"
        records = team / "land" / "wo"
        checkout = team / "workcrews" / "hooks" / "checkout"
        records.mkdir(parents=True)
        checkout.mkdir(parents=True)
        (home / "tmp").mkdir(parents=True)
        if leftover:
            tree.mkdir(parents=True)
        (records / "finished-request.landed.json").write_text(
            json.dumps({"zone": "hooks", "tree": str(tree)}), encoding="utf-8"
        )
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
            env_name("CODETEAM_HOME"): str(ROOT),
            env_name("CODETEAM_SWT"): str(checkout),
            env_name("CODETEAM_MANIFEST"): str(manifest),
            env_name("CODETEAM_SESSION"): "Coord-Fixture",
        }
        event = {"tool_name": "Agent", "tool_input": {
            "subagent_type": "request-lead", "description": "A fixture request", "prompt": "Fixture only"
        }, "cwd": str(checkout)}
        result = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "hook-agent-effort-guard.py")],
            input=json.dumps(event), cwd=checkout, env=env, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr or result.stdout
        assert result.stderr == ""
        if leftover:
            decision = json.loads(result.stdout)["hookSpecificOutput"]
            assert decision["hookEventName"] == "PreToolUse"
            assert decision["permissionDecision"] == "deny"
            reason = decision["permissionDecisionReason"]
            assert str(tree) in reason
            assert "on-disk-after-landed" in reason
            assert "make zone-clean" in reason
        else:
            assert result.stdout == ""

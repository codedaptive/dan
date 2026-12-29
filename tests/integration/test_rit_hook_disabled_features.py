# codechi:test rit
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
team_env = runpy.run_path(ROOT / "tests/runtime/integration/test_zone_guard_team_env.py")["team_env"]


@pytest.mark.parametrize("harness,expected", [
    ("codex", ["other_feature", "moot_note"]),
    ("claude", ["other_feature"]),
])
def test_lane_stop_disabled_features(tmp_path, harness, expected):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    manifest = Path(env["CODETEAM_MANIFEST"])
    manifest.write_text('product = "product"\nbase = "main"\n' + manifest.read_text())
    state = manifest.parent / "team/v2/state.json"
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"cli": {"disabled_features": ["other_feature"]},
                                 "other": {"disabled_features": ["untouched"]}}))
    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text("")
    payload = {"hook_event_name": "Stop", "session_id": "thread-123", "cwd": str(repo),
               "transcript_path": str(transcript), "stop_hook_active": False}
    hooks = ROOT / "share/claude-hooks"
    command = ([sys.executable, str(hooks / "codex-hook.py"), "zone-guard.py", "stop"]
               if harness == "codex" else [sys.executable, str(hooks / "zone-guard.py"), "stop"])
    for _ in range(2):
        result = subprocess.run(command, input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    records = json.loads(state.read_text())
    assert records["cli"]["disabled_features"] == expected
    assert records["other"]["disabled_features"] == ["untouched"]

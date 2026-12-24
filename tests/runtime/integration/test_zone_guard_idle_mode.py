# codechi:test rit
"""The context hook's handoff instructions follow the team's idle mode."""
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


COMPACT_REQUIRED = ("end your turn", "the loop types", "yourself")
COMPACT_ORDER = ("/refocus", "/prepare-for-compact", "/compact", "/recover-from-compact")


@pytest.mark.parametrize("idle_mode,required,forbidden,order", [
    pytest.param(b'idle_mode = "clear"',
                 ("/refocus", "/start-clean", ".claude/commands/start-clean.md", "the loop types /refocus", "the loop clears this session"),
                 "prepare-for-compact", ("/refocus", "/start-clean"), id="clear"),
    pytest.param(b'idle_mode = "compact"', COMPACT_REQUIRED, "start-clean", COMPACT_ORDER, id="compact"),
    pytest.param(b"", COMPACT_REQUIRED, "start-clean", COMPACT_ORDER, id="unset"),
    pytest.param(b'idle_mode = "clear"\n# \xff', COMPACT_REQUIRED, "start-clean", COMPACT_ORDER, id="unreadable"),
])
def test_context_idle_mode(run_hook, tmp_path, idle_mode, required, forbidden, order):
    home = tmp_path
    repo = home / "devlop/team-x/workcrews/Widget/repo-Widget"
    repo.mkdir(parents=True)
    manifest = home / "team.toml"
    manifest.write_bytes(b"[v2]\n" + idle_mode + b"\n")
    transcript = home / "transcript.jsonl"
    transcript.write_text(json.dumps({"type": "assistant", "message": {"usage": {
        "input_tokens": 10, "cache_read_input_tokens": 149990, "output_tokens": 0,
    }}}) + "\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SWT'): str(repo),
                env_name('CODETEAM_SESSION'): "Widget", env_name('CODETEAM_ZONE'): "packages/Widget",
                env_name('CODETEAM_CTX_WINDOW'): "200000"})
    result = run_hook(HOOK, ("context",),
                            input=json.dumps({"session_id": "test", "transcript_path": str(transcript)}),
                            cwd=repo, env=env)
    assert result.returncode == 0
    context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    for token in required:
        assert token in context
    assert forbidden not in context
    at = 0
    for command in order:
        found = context.find(command, at)
        assert found >= 0, f"{command} not after offset {at}"
        at = found + len(command)

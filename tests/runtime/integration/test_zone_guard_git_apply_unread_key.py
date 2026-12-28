# codechi:test zit
from zone_guard_git_apply_fixtures import judge_apply

import pytest


@pytest.mark.parametrize("session,command,expected,token", [
    pytest.param(seat, command, expected, token, id=f"unread-key-{seat.lower()}-{form}")
    for seat in ("Kong", "Docs", "Widget", "Designer-Dan", "Orchestrator")
    for form, command, expected, token in (
        ("attached", "K=alias.zap V='!echo x > docs/design/SPEC.md' git -c alias.zap=status --config-env=\"$K=V\" zap",
         2, "`--config-env=$K=V`"),
        ("pipe", 'echo patch | K=alias.zap V=apply git -c alias.zap=status --config-env="$K=V" zap',
         2, "`--config-env=$K=V`"),
        ("separate", 'git -c alias.zap=status --config-env "$K=V" zap', 2, "$K=V"),
        ("config", 'git -c alias.zap=status -c "$K=!touch x" zap', 2, "$K=!touch x"),
        ("control", "git -c alias.zap=status zap", 0, ""),
        ("include", "echo patch | git -c include.path=f apply", 2, "`-c include.path=f`"),
    )
])
def test_git_apply_unread_key(tmp_path, run_hook, session, command, expected, token):
    result = judge_apply(tmp_path, run_hook, session, command, None, token)
    assert result.returncode == expected, result.stderr
    if expected:
        assert token in result.stderr
    else:
        assert result.stderr == ""

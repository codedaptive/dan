# codechi:test zut
import json
import re

import pytest

from dan.team.team import Team
from dan.team.team_launch_refused import LaunchRefused


@pytest.mark.parametrize("argv,env,settings,routing,tokens", [
    pytest.param(["--model", "claude-opus-5-5"], {}, None, None, None, id="valid"),
    pytest.param(["--model", "gemini-4-neon-high"], {}, None, None,
                 ("gemini-4-neon-high", "--model", "agy", "model not allowed in this harness"), id="bad-model"),
    pytest.param(["--model", "claude-opus-5-5"], {"CLAUDE_CODE_SUBAGENT_MODEL": "gemini-helium-high"}, None, None,
                 ("gemini-helium-high", "env CLAUDE_CODE_SUBAGENT_MODEL", "agy"), id="bad-env"),
    pytest.param(["--model", "claude-opus-5-5", "--model", "claude-opus-5-5"], {}, None, None,
                 ("flags", "claude-opus-5-5, claude-opus-5-5", "one explicit model required"), id="two-models"),
    pytest.param(["--model", "claude-opus-5-5", "--settings", json.dumps({"model": "gemini-helium-high"})],
                 {}, {"model": "gemini-helium-high"}, None,
                 ("settings model", "gemini-helium-high", "agy"), id="bad-settings"),
    pytest.param(["--model", "claude-opus-5-5"], {}, None, {"families": ["gpt"]},
                 ("claude-opus-5-5", "--model", "(allowed harnesses: claude)", "[routing] families"), id="routing"),
])
def test_check_launch(argv, env, settings, routing, tokens):
    from dan.team.team_check_launch import check_launch

    result = check_launch("Example-seat", argv, env, settings, routing=routing)
    if tokens is None:
        assert result is None
    else:
        assert result is not None
        for token in ("Example-seat", *tokens):
            assert token in result


@pytest.mark.parametrize("key,manifest,resume,tokens", [
    pytest.param("orc", {"model": "claude-opus-5-5"}, False, None, id="orc-valid"),
    pytest.param("alpha", {"model": "claude-opus-5-5"}, False, None, id="lane-valid"),
    pytest.param("orc", {"model": "gemini-4-neon-high"}, False,
                 ("Orchestrator", "gemini-4-neon-high", "--model"), id="orc-bad-model"),
    pytest.param("orc", {"model": "claude-opus-5-5", "env": {"CLAUDE_CODE_SUBAGENT_MODEL": "gemini-helium-high"}},
                 False, ("Orchestrator", "gemini-helium-high", "env CLAUDE_CODE_SUBAGENT_MODEL"), id="orc-bad-env"),
    pytest.param("alpha", {"model": "gemini-4-neon-high"}, True,
                 ("Coordinator-alpha", "gemini-4-neon-high", "--model"), id="resume-bad-model"),
])
def test_write_launch_script_checks_line(tmp_path, team_inputs, key, manifest, resume, tokens):
    cwd = tmp_path / "zwt" / "alpha"
    manifest = {**manifest, "lanes": [{"name": "alpha", "path": ".", "workdir": str(cwd)}]}
    team = Team(*team_inputs(tmp_path, manifest=manifest))
    files = team.ports.files
    if resume:
        slug = re.sub("[^A-Za-z0-9]", "-", str(cwd))
        transcript = tmp_path / ".claude/projects" / slug / "sid-old.jsonl"
        files.ensure_folder(transcript.parent)
        files.write_text(transcript, "{}\n")
    path = team.dir / "launch" / f"{key}.sh"
    if tokens is None:
        written, sid = team.write_launch_script(team.session(key))
        assert written == path
        assert sid
        assert files.exists(path)
    else:
        with pytest.raises(LaunchRefused) as exc:
            team.write_launch_script(team.session(key), resume_sid="sid-old" if resume else None)
        for token in tokens:
            assert token in str(exc.value)
        assert not files.exists(path)

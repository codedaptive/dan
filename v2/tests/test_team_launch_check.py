# codechi:test zut
import re

import pytest

from dan.model.model_refused import ModelRefused
from dan.team.team import Team


@pytest.mark.parametrize("key,manifest,resume,tokens,source", [
    pytest.param("orc", {"model": "claude-opus-5-5"}, False, None, None, id="orc-valid"),
    pytest.param("orc", {"model": "  "}, False,
                 ("Orchestrator", "refused --model: missing model"), "--model", id="orc-blank-model"),
    pytest.param("alpha", {"model": "claude-opus-5-5"}, False, None, None, id="lane-valid"),
    pytest.param("orc", {"model": "gemini-4-neon-high"}, False,
                 ("Orchestrator", "refused model gemini-4-neon-high from --model"), "--model", id="orc-bad-model"),
    pytest.param("orc", {"model": "claude-opus-5-5", "env": {"CLAUDE_CODE_SUBAGENT_MODEL": "gemini-helium-high"}},
                 False, ("Orchestrator", "refused model gemini-helium-high from CLAUDE_CODE_SUBAGENT_MODEL"),
                 "CLAUDE_CODE_SUBAGENT_MODEL", id="orc-bad-env"),
    pytest.param("alpha", {"model": "gemini-4-neon-high"}, True,
                 ("Coordinator-alpha", "refused model gemini-4-neon-high from --model"), "--model", id="resume-bad-model"),
    pytest.param("orc", {"model": "claude-opus-5-5", "routing": {"families": ["gpt"]}}, False,
                 ("Orchestrator", "refused model claude-opus-5-5 from --model", "[routing] families"),
                 "--model", id="orc-routing-refused"),
])
def test_write_launch_script_checks_line(tmp_path, team_inputs, key, manifest, resume, tokens, source):
    cwd = tmp_path / "zwt" / "alpha"
    manifest = {**manifest, "lanes": [{"name": "alpha", "path": ".", "workdir": str(cwd)}]}
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, manifest=manifest))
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
        with pytest.raises(ModelRefused) as exc:
            team.write_launch_script(team.session(key), resume_sid="sid-old" if resume else None)
        assert exc.value.source == source
        for token in tokens:
            assert token in str(exc.value)
        assert not files.exists(path)

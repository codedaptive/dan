# codechi:test zit
import json

import pytest

from zone_guard_docs_files_fixtures import HOOK


@pytest.mark.parametrize("script,expected,token", [
    pytest.param("1e git branch -D zone/x\n", 2, "may not move its zone ref", id="lane-sed-file-e-zone-ref"),
    pytest.param("p\n", 0, "", id="lane-sed-file-plain"),
    pytest.param(None, 2, "cannot read script file", id="lane-sed-file-missing"),
])
def test_pretool_sed_script_commands(run_hook, docs_team, tmp_path, script, expected, token):
    home, _, _, folder, _, env = docs_team(tmp_path, "Widget", "request", "", False)
    env.pop("X", None)
    env.pop("UNSET_N", None)
    if script is not None:
        (folder / "h.sed").write_text(script)
    payload = {"tool_name": "Bash", "tool_input": {"command": "sed -f h.sed README.md"}, "cwd": str(folder)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=folder)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected, result.stderr
    if expected == 0:
        assert result.stderr == ""
    else:
        assert token in result.stderr

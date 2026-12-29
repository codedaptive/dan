# codechi:test zit
import json
import os
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

from codeteam2.machine import machine
from codeteam2.program import loop_session, open_team
from dan.adapters.native_cli_probe import NativeCliProbe
from dan.adapters.proc import ProcAdapter
from dan.adapters.team import LegacySeats
from dan.team import team_claude_child
from dan.team.team_compose import compose_team
from dan.team.team_claude_child import launch_claude_child


@pytest.mark.parametrize("case,model", [
    pytest.param("accepted", "claude-opus-5-5", id="accepted-model"),
    pytest.param("refused", "gpt-5.4", id="refused-model"),
    pytest.param("missing", "claude-opus-5-5", id="missing-cli"),
])
def test_launch_claude_child(tmp_path, monkeypatch, case, model):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    claude = tmp_path / "configured-claude"
    monkeypatch.setenv("CODETEAM_CLAUDE_BIN", str(claude))
    if case != "missing":
        claude.write_text(
            '#!/bin/sh\n'
            'if [ "$1" = "--version" ]; then printf "test cli\\n"; exit 0; fi\n'
            'printf "<%s>\\n" "$@"\n'
            'printf "cwd=<%s>\\ncomplete\\n" "$PWD"\n'
        )
        claude.chmod(0o755)
    cwd = tmp_path / "working folder"
    cwd.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "scratch"\nrepo = {json.dumps(str(cwd))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        'repo_name = "scratch"\nbase = "main"\nmodel = "claude-opus-5-5"\n'
        'harness = "codex"\ncodex_model = "gpt-5.4"\n[v2]\nmcp = false\n'
    )
    session = loop_session.__wrapped__()
    messages = []
    if case == "accepted":
        team = open_team(manifest, session=session)
    else:
        team = compose_team(session, session.Team(str(manifest)), files=machine.files, clock=machine.clock,
                            proc=ProcAdapter(), env=os.environ, home=tmp_path, log=messages.append,
                            seats_factory=LegacySeats, probe_factory=NativeCliProbe)
    (team.data.home / "team.json").write_text('{"lanes": {}}')
    prompt = 'literal $HOME; $(not-a-command) "quoted"'
    check_launch = Mock(wraps=team_claude_child.check_launch)
    monkeypatch.setattr(team_claude_child, "check_launch", check_launch)
    spawn = Mock(wraps=team.proc.spawn_detached)
    monkeypatch.setattr(team.proc, "spawn_detached", spawn)

    launch = launch_claude_child(team, "orc", model, prompt, cwd)

    if case != "missing":
        check_launch.assert_called_once()
        assert check_launch.call_args.args[1] == ["-p", "--model", model, "--", prompt]
        assert check_launch.call_args.kwargs.get("parent") == "codex"

    if case != "accepted":
        assert launch.started is False
        assert not launch.child_id
        if case == "refused":
            assert "refused model gpt-5.4" in launch.reason
            assert launch.report_file is None
            assert not (team.dir / "claude-children").exists()
            spawn.assert_not_called()
            return
        assert str(claude) in launch.reason
        assert any(str(claude) in message for message in messages)
        notes = [json.loads(path.read_text()) for path in team.ports.seats.inbox("orc").glob("*.json")]
        assert [(note["from"], note["type"]) for note in notes] == [("codeteam", "NOTE")]
        assert str(claude) in notes[0]["text"]
        return

    assert launch.started is True
    assert launch.child_id
    report = Path(launch.report_file)
    assert report.is_absolute()
    deadline = time.monotonic() + 10
    output = ""
    while time.monotonic() < deadline:
        if report.exists():
            output = report.read_text()
            if output.endswith("complete\n"):
                break
        time.sleep(0.01)
    assert output == f'<-p>\n<--model>\n<{model}>\n<-->\n<{prompt}>\ncwd=<{cwd.resolve()}>\ncomplete\n'

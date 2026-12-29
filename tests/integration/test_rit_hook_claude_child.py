# codechi:test rit
import json
import os
import time
from io import StringIO
from pathlib import Path

import pytest


def test_rit_agent_effort_guard_local_ports_launch_claude_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    for name in tuple(os.environ):
        if name.startswith(("CODETEAM_", "HERDR_", "CT_", "GIT_")):
            monkeypatch.delenv(name, raising=False)
    home = tmp_path / "home"
    home.mkdir()
    cwd = tmp_path / "working folder"
    cwd.mkdir()
    root = tmp_path / "scratch team"
    team_home = root / "team"
    team_home.mkdir(parents=True)
    (team_home / "team.json").write_text('{"lanes": {}}')
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        'product = "rit-claude-child"\nbase = "main"\nrepo_name = "scratch"\n'
        f'repo = {json.dumps(str(cwd))}\nworktree_root = {json.dumps(str(root))}\n'
        'harness = "codex"\nmodel = "gpt-5.4"\neffort = "high"\n[v2]\nmcp = false\n'
    )
    claude = home / "configured-claude"
    claude.write_text(
        '#!/bin/sh\n'
        'if [ "$1" = "--version" ]; then printf "scratch cli\\n"; exit 0; fi\n'
        'printf "<%s>\\n" "$@"\n'
        'printf "cwd=<%s>\\ncomplete\\n" "$PWD"\n'
    )
    claude.chmod(0o755)
    for name, value in {
        "HOME": home,
        "CODETEAM_HOME": Path(__file__).resolve().parents[2],
        "CODETEAM_MANIFEST": manifest,
        "CODETEAM_SESSION": "orc",
        "CODETEAM_CLAUDE_BIN": claude,
        "CODETEAM_CLAUDE_JSON": home / ".claude.json",
    }.items():
        monkeypatch.setenv(name, str(value))
    monkeypatch.chdir(cwd)

    from dan.hooks.agent_effort_guard.main import main
    from dan.program.hooks import session

    model = "claude-opus-5-5"
    prompt = 'literal $HOME; $(not-a-command) "quoted"'
    payload = {
        "hook_event_name": "PreToolUse", "session_id": "parent-thread", "cwd": str(cwd),
        "tool_name": "spawn_agent",
        "tool_input": {"agent_type": "worker", "model": model, "message": prompt},
    }
    status = main(StringIO(json.dumps(payload)), session)

    captured = capsys.readouterr()
    assert (status, captured.out) == (2, "")
    reports = tuple((team_home / "v2" / "claude-children").glob("*.report"))
    assert len(reports) == 1, captured.err
    report = reports[0]
    assert str(report) in captured.err
    assert report.stem in captured.err
    output = ""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        output = report.read_text()
        if output.endswith("complete\n"):
            break
        time.sleep(0.01)
    assert output == f'<-p>\n<--model>\n<{model}>\n<-->\n<{prompt}>\ncwd=<{cwd.resolve()}>\ncomplete\n'

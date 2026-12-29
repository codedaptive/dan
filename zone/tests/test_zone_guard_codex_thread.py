# codechi:test zut
import json
import runpy
import sys
from pathlib import Path

import pytest

from dan.hooks.codex_thread import codex_thread
from dan.hooks.session import Session
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("source,transcript,session_id,expected", [
    pytest.param("startup", None, "0193e4f1-7aa0-7b43-9b88-3217f2c5e8aa", {
        "harness": "codex", "thread_id": "0193e4f1-7aa0-7b43-9b88-3217f2c5e8aa", "source": "startup",
    }, id="upstream-0.180.0-startup-null"),
    pytest.param("resume", "/rollouts/thread.jsonl", "0193e4f1-7aa0-7b43-9b88-3217f2c5e8aa", {
        "harness": "codex", "thread_id": "0193e4f1-7aa0-7b43-9b88-3217f2c5e8aa", "source": "resume",
        "rollout": "/rollouts/thread.jsonl",
    }, id="upstream-0.180.0-resume-path"),
    pytest.param("startup", None, None, None, id="upstream-0.180.0-missing-session-id"),
])
def test_codex_thread(source, transcript, session_id, expected):
    payload = {"cwd": "/work", "hook_event_name": "SessionStart", "model": "gpt-5.4",
               "permission_mode": "default", "source": source, "transcript_path": transcript}
    if session_id is not None:
        payload["session_id"] = session_id
    ctx = Session(**hook_inputs({"CODETEAM_SESSION": "alpha"}, json.dumps(payload), seats=[
        {"key": "alpha", "display": "Alpha", "home": "/seats/alpha"},
    ]))
    codex_thread(ctx)
    files = ctx.ports.files
    path = Path("/seats/alpha/.thread.json")
    if expected is None:
        assert not files.exists(path)
        assert files.exists(ctx.LOG)
        assert "session_id" in files.read_text(ctx.LOG)
    else:
        assert json.loads(files.read_text(path)) == expected


@pytest.mark.parametrize("argv", [
    pytest.param(["codex-hook.py", "codex-thread.py"], id="mapped"),
    pytest.param(["codex-thread.py"], id="direct"),
])
def test_missing_codeteam_session_diagnostic(argv, monkeypatch, capsys):
    monkeypatch.delenv("CODETEAM_SESSION", raising=False)
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(sys, "dont_write_bytecode", sys.dont_write_bytecode)
    hook = Path(__file__).resolve().parents[2] / "share" / "claude-hooks" / argv[0]
    monkeypatch.syspath_prepend(str(hook.parent))
    try:
        runpy.run_path(str(hook), run_name="__main__")
    except SystemExit as error:
        assert error.code in (None, 0)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "CODETEAM_SESSION" in captured.err

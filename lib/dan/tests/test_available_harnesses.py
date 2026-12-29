# codechi:test zut
from unittest.mock import Mock

import pytest

from dan.adapters.available_harnesses import available_harnesses
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.errors import ProcessError
from dan.model.harness import Harness
from dan.model.process import Result


@pytest.mark.parametrize("unavailable,mode,expected", [
    pytest.param(None, None, frozenset({Harness.CLAUDE_CODE, Harness.CODEX, Harness.AGY, Harness.GROK}), id="all-success"),
    pytest.param("claude", "missing", frozenset({Harness.CODEX, Harness.AGY, Harness.GROK}), id="claude-missing"),
    pytest.param("codex", "missing", frozenset({Harness.CLAUDE_CODE, Harness.AGY, Harness.GROK}), id="codex-missing"),
    pytest.param("agy", "missing", frozenset({Harness.CLAUDE_CODE, Harness.CODEX, Harness.GROK}), id="agy-missing"),
    pytest.param("grok", "missing", frozenset({Harness.CLAUDE_CODE, Harness.CODEX, Harness.AGY}), id="grok-missing"),
    pytest.param("claude", "non-executable", frozenset({Harness.CODEX, Harness.AGY, Harness.GROK}), id="claude-non-executable"),
    pytest.param("codex", "non-executable", frozenset({Harness.CLAUDE_CODE, Harness.AGY, Harness.GROK}), id="codex-non-executable"),
    pytest.param("agy", "non-executable", frozenset({Harness.CLAUDE_CODE, Harness.CODEX, Harness.GROK}), id="agy-non-executable"),
    pytest.param("grok", "non-executable", frozenset({Harness.CLAUDE_CODE, Harness.CODEX, Harness.AGY}), id="grok-non-executable"),
    pytest.param("claude", "failed", frozenset({Harness.CODEX, Harness.AGY, Harness.GROK}), id="claude-failed"),
    pytest.param("codex", "failed", frozenset({Harness.CLAUDE_CODE, Harness.AGY, Harness.GROK}), id="codex-failed"),
    pytest.param("agy", "failed", frozenset({Harness.CLAUDE_CODE, Harness.CODEX, Harness.GROK}), id="agy-failed"),
    pytest.param("grok", "failed", frozenset({Harness.CLAUDE_CODE, Harness.CODEX, Harness.AGY}), id="grok-failed"),
])
def test_available_harnesses(unavailable, mode, expected):
    proc = FakeProc(FakeClock())
    for name in ("claude", "codex", "agy", "grok"):
        if name == unavailable and mode == "missing":
            continue
        if name == unavailable and mode == "non-executable":
            proc.programs[name] = Mock(side_effect=ProcessError("permission denied"))
        else:
            code = 1 if name == unavailable and mode == "failed" else 0
            proc.programs[name] = Mock(return_value=(0, Result(code)))

    assert available_harnesses(proc) == expected
    for name, program in proc.programs.items():
        assert program.call_count == 1
        assert program.call_args.args[0].argv == (name, "--version")

from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("model,case,expected,source,reason", [
    pytest.param("claude-sonnet-4-5", "success", "claude", "toml", None, id="claude-peer"),
    pytest.param("gpt-5.4", "success", "spawn_agent", "toml", None, id="openai-native"),
    pytest.param("claude-sonnet-4-5", "launch-failed", "unavailable", "toml",
                 "helper-unavailable: reviewer model=claude-sonnet-4-5 harness=claude_code launch-failed",
                 id="claude-unavailable"),
    pytest.param("claude-sonnet-4-5", "nonzero-exit", "unavailable", "toml",
                 "helper-unavailable: reviewer model=claude-sonnet-4-5 harness=claude_code nonzero-exit",
                 id="claude-nonzero-exit"),
    pytest.param(None, "missing", "unavailable", "missing",
                 "helper-unavailable: reviewer model=none harness=none agent-source-missing",
                 id="agent-source-missing"),
    pytest.param("unsupported-model", "unsupported", "unavailable", "toml",
                 "helper-unavailable: reviewer model=unsupported-model harness=none model-unsupported",
                 id="model-unsupported"),
    pytest.param("claude-sonnet-4-5", "success", "claude", "markdown", None,
                 id="claude-source-without-toml"),
])
def test_helper_command(tmp_path, capsys, model, case, expected, source, reason):
    from codeteam2.cli import main

    home = tmp_path / "home"
    agents = tmp_path / "codex" / "agents"
    agents.mkdir(parents=True)
    if source == "toml":
        (agents / "reviewer.toml").write_text(
            f'model = "{model}"\ndeveloper_instructions = "Review carefully."\n'
        )
    elif source == "markdown":
        roles = tmp_path / "claude" / "agents"
        roles.mkdir(parents=True)
        (roles / "reviewer.md").write_text(
            f"---\nname: reviewer\ndescription: Crew agent\nmodel: {model}\n---\nReview carefully.\n"
        )
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fixture"\nclaude_source = "{tmp_path / "claude"}"\n'
        '[[lanes]]\nname = "alpha"\nharness = "codex"\n'
    )
    environ = {env_name("CODETEAM_MANIFEST"): str(manifest),
               "CODEX_HOME": str(agents.parent), "HOME": str(home)}
    proc = FakeProc(FakeClock())
    claude = str(home / ".local" / "bin" / "claude")
    if case != "launch-failed":
        proc.programs[claude] = lambda request: (0, Result(
            1 if case == "nonzero-exit" else 0, b"review complete\n", b"private error detail"))
    proc.programs[str(home / ".local" / "bin" / "codex")] = lambda request: (0, Result(0))

    rc = main(["helper", "alpha", "reviewer", "Check the patch."], environ=environ, proc=proc)
    output = capsys.readouterr()
    calls = [process.invocation for process in proc.processes.values()]
    if expected == "claude":
        assert rc == 0
        assert len(calls) == 1
        argv = calls[0].argv
        assert Path(argv[0]) == Path(claude) and Path(argv[0]).is_absolute()
        assert "-p" in argv
        assert model in argv
        brief = " ".join(argv) + calls[0].stdin.decode()
        assert "Review carefully." in brief
        assert "Check the patch." in brief
        assert "review complete" in output.out
    else:
        assert rc != 0
        assert expected in output.err.lower()
        assert len(calls) == (1 if case == "nonzero-exit" else 0)
        fault_log = fault_log_path(str(home))
        if expected == "unavailable":
            faults = fault_log.read_text().splitlines()
            assert len(faults) == 1
            fault = parse_fault_line(faults[0])
            assert fault is not None
            assert fault.reason == reason
            assert len(fault.reason.encode("utf-8")) < 256
            assert "Check the patch." not in fault.reason
            assert "Review carefully." not in fault.reason
            assert "private error detail" not in fault.reason
        else:
            assert "unavailable" not in output.err.lower()
            assert not fault_log.exists()

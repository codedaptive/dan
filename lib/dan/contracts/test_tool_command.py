# codechi:test zut
"""Tool-check needs text on both streams, even from a failed command."""

import pytest


def test_tool_output(tool_command, tmp_path):
    run, program = tool_command
    argv = [*program, "report"]
    result = run(argv, cwd=tmp_path)
    assert result.args == argv
    assert result.returncode == 4
    assert result.stdout == f"{tmp_path}\nreport\n"
    assert result.stderr == "diagnostic\n"


def test_env_reaches_child(tool_command):
    run, program = tool_command
    result = run([*program, "env"], env={"DAN_PROBE": "landing-probe"})
    assert result.stdout == "landing-probe\n"


def test_missing_command(tool_command, tmp_path):
    run, _ = tool_command
    with pytest.raises(OSError):
        run([str(tmp_path / "missing")])


def test_bad_text(tool_command):
    run, program = tool_command
    with pytest.raises(UnicodeDecodeError):
        run([*program, "invalid"])

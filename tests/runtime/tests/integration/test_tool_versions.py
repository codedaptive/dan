import importlib.machinery
import importlib.util
import os
from pathlib import Path
import sys

import pytest


pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")


@pytest.mark.parametrize(
    "expected,exact,absent",
    [
        pytest.param("  INFO tm 0.3.0 is behind v0.10.0", True, None, id="behind-tm"),
        pytest.param("  PASS mr 0.2.0 is current (v0.2.0)", True, "  INFO mr ", id="current-mr"),
        pytest.param("  INFO tn not installed", True, None, id="not-installed-tn"),
        pytest.param("  INFO ts has no release tag", False, None, id="no-release-tag-ts"),
    ],
)
def test_tool_versions(tool_environment, monkeypatch, capsys, expected, exact, absent):
    home, tools = tool_environment
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    script = Path(__file__).resolve().parents[4] / "bin" / "codeteam-check-team"
    loader = importlib.machinery.SourceFileLoader("check_team_under_test", str(script))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)

    module.tool_versions()

    lines = capsys.readouterr().out.splitlines()
    assert module.bad == 0
    assert any(line == expected if exact else line.startswith(expected) for line in lines)
    if absent:
        assert not any(line.startswith(absent) for line in lines)

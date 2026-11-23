import importlib.machinery
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.fixture(scope="module")
def tool_environment(tmp_path_factory):
    root = tmp_path_factory.mktemp("tool-versions")
    home = root / "home"
    teams = home / "devlop" / "codeteam" / "teams"
    teams.mkdir(parents=True)
    tools = root / "bin"
    tools.mkdir()
    git = shutil.which("git")
    (tools / "git").symlink_to(git)

    for team, tags in {
        "tessera": ("keep/v54/x", "keep/v54/y"),
        "temperare": ("v0.2.0", "v0.3.0", "v0.10.0"),
        "mortar": ("v0.1.0", "v0.2.0"),
        "tensile": (),
    }.items():
        repo = root / team
        repo.mkdir()
        subprocess.run([git, "init", "-q", str(repo)], check=True)
        subprocess.run(
            [git, "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-q", "--allow-empty", "-m", "initial"],
            check=True,
        )
        for tag in tags:
            subprocess.run([git, "-C", str(repo), "tag", tag], check=True)
        (teams / f"{team}.toml").write_text(f"repo = {json.dumps(str(repo))}\n")

    for cmd, version in {
        "tm": "temperare 0.3.0 (unknown)",
        "mr": "mortar 0.2.0 unknown",
        "ts": "0.1.0 (df520cedd765)",
    }.items():
        script = tools / cmd
        script.write_text(f"#!/bin/sh\necho '{version}'\n")
        script.chmod(0o755)
    return home, tools


@pytest.mark.parametrize(
    "expected,exact,absent",
    [
        pytest.param("  INFO tm 0.3.0 is behind v0.10.0", True, None, id="behind-tm"),
        pytest.param("  PASS mr ", False, "  INFO mr ", id="current-mr"),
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

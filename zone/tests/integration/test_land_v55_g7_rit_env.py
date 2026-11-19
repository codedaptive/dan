"""G7 commands carry integration and RIT selectors into their subprocesses."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_g7_rit_env", str(ROOT / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

from codeteam_rit_command import rit_command


@pytest.mark.parametrize("shell", ["/bin/zsh", "/bin/bash", "/bin/sh"])
def test_g7_printed_commands_export_environment_to_make(shell, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "check_slot_steps", Mock(return_value=None))
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[
        ("RIT", rit_command("make zone-test-one DIR={dir}", "rit_").replace("{dir}", "app")),
        ("plain", "make zone-test-one DIR=app"),
    ]))
    team = SimpleNamespace(c=lambda key, default=None: default)
    commands = cl.g7_commands(team, tmp_path, "base", ["app/a.py"])
    printed = capsys.readouterr().out.splitlines()
    assert printed == [f"G7: run these commands in {tmp_path}, and only these:",
                       *[f"  {step['command']}" for step in commands]]
    assert [step["step"] for step in commands] == ["RIT", "plain"]

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    make = bin_dir / "make"
    make.write_text("#!/bin/sh\nprintf '%s\\n' \"${GROUP-}\" \"${CODETEAM_TEST_GROUP-}\" "
                    "\"${CODETEAM_RIT_SELECTOR-}\" > \"$OUTPUT_FILE\"\n")
    make.chmod(0o755)
    env = {key: value for key, value in os.environ.items()
           if key != "GROUP" and not key.startswith("CODETEAM_")}
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    env["OUTPUT_FILE"] = str(tmp_path / "environment")
    results = []
    for line in printed[1:]:
        subprocess.run([shell, "-c", line.strip()], cwd=tmp_path, env=env, check=True, timeout=120)
        results.append((tmp_path / "environment").read_text().splitlines())
    assert results[0][0] == "integration"
    assert results[0][1] == "integration"
    assert results[0][2] == "rit_"
    assert results[1] == ["integration", "integration", ""]

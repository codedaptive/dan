import os
from pathlib import Path
import plistlib
import subprocess
import sys
import time

import pytest

import buildq.runner.install as install_module
from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX


LABEL = f"{LABEL_PREFIX}.codeteam-buildq"
OLD_LABEL = f"{OLD_LABEL_PREFIX}.codeteam-buildq"
ERROR = "Bootstrap failed: 5: Input/output error"
EXISTING = b"existing running job plist"


@pytest.mark.parametrize(
    "answers,exit_code,existing,steps,error,agents_exist",
    [
        pytest.param(dict(prints=[113]), 0, None,
                     ["bootout", "print", "bootout", "print", "bootout", "print", "bootstrap"],
                     None, True, id="unloaded"),
        pytest.param(dict(prints=[113]), 0, None,
                     ["bootout", "print", "bootout", "print", "bootout", "print", "bootstrap"],
                     None, False, id="missing-launchagents"),
        pytest.param(dict(bootstraps=[(5, ERROR), (5, ERROR)]), 1, None,
                     ["bootout", "print", "bootout", "print", "bootout", "print", "bootstrap", "bootstrap"],
                     ERROR, True, id="bootstrap-fails-twice"),
        pytest.param(dict(prints=[0]), 1, None, ["bootout", "print"], OLD_LABEL, True, id="old-still-loaded"),
        pytest.param(dict(prints=[0]), 1, EXISTING, ["bootout", "print"], OLD_LABEL, True,
                     id="refused-keeps-new-plist"),
    ],
)
def test_install(answers, exit_code, existing, steps, error, agents_exist, fake_launchctl, install_tmp_path, monkeypatch, capsys):
    tmp_path = install_tmp_path
    real_home = str(Path.home())
    root = tmp_path / "checkout"
    agents = tmp_path / "Library" / "LaunchAgents"
    if agents_exist:
        agents.mkdir(parents=True)
    plist = agents / f"{LABEL}.plist"
    if existing is not None:
        plist.write_bytes(existing)
    fake = fake_launchctl(**answers)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(install_module, "ROOT", root)
    monkeypatch.setattr(os, "getuid", lambda: 1234)
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(time, "sleep", fake.sleep)

    install_error = None
    try:
        install_module.install()
        code = 0
    except SystemExit as raised:
        code = raised.code
    except OSError as raised:
        install_error = raised
        code = None
    output = capsys.readouterr()

    assert install_error is None, f"install raised {install_error!r}"
    assert code == exit_code
    assert [argv[1] for argv, _ in fake.calls] == steps
    assert fake.calls[0][0][2] == f"gui/1234/{OLD_LABEL}"
    if error is not None:
        assert (root / "run").exists() == (steps[-1] == "bootstrap")
        assert error in output.err
        assert LABEL in output.err
        if existing is None:
            assert not plist.exists()
        else:
            assert plist.read_bytes() == existing
        return

    assert output.out.strip() == f"installed {LABEL}"
    assert (root / "run").is_dir()
    data = plist.read_bytes()
    assert real_home.encode() not in data
    assert b"~" not in data
    values = plistlib.loads(data)
    assert "WorkingDirectory" not in values
    expected = {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(root / "bin" / "codeteam-buildq"), "--standby"],
        "EnvironmentVariables": {
            "PATH": f"{tmp_path}/.cargo/bin:/opt/homebrew/bin:{tmp_path}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": str(tmp_path),
        },
        "ProcessType": "Interactive",
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(root / "run" / "buildq.log"),
        "StandardErrorPath": str(root / "run" / "buildq.log"),
    }
    for key, value in expected.items():
        assert values[key] == value

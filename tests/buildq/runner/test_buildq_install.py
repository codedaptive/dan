# codechi:test zit
import plistlib
import sys
from pathlib import Path

import dan.buildq.runner.install as install_module
import pytest
from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
from dan.model.jobs import PREFIX as LABEL_PREFIX
from dan.testing.buildq import install_message, installation, observe_retirement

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
def test_install(answers, exit_code, existing, steps, error, agents_exist, ports, tmp_path, capsys):
    real_home = str(Path.home())
    root = tmp_path / "checkout"
    agents = tmp_path / "Library" / "LaunchAgents"
    if agents_exist:
        ports.files.ensure_folder(agents)
    plist = agents / f"{LABEL}.plist"
    if existing is not None:
        ports.files.write_atomic(plist, existing)
    fake = installation(ports, LABEL, answers)

    output = install_message(install_module.install, ports, exit_code == 1)
    assert capsys.readouterr() == ("", "")
    assert [action for action, _ in fake.actions] == steps
    assert f"gui/{ports.uid}/{fake.actions[0][1]}" == f"gui/1234/{OLD_LABEL}"
    if error is not None:
        assert ports.files.exists(root / "run") == (steps[-1] == "bootstrap")
        assert error in output
        assert LABEL in output
        if existing is None:
            assert not ports.files.exists(plist)
        else:
            assert ports.files.read_bytes(plist) == existing
        return

    assert output == f"installed {LABEL}"
    assert (ports.files.exists(root / "run") and ports.files.info(root / "run").is_dir)
    data = ports.files.read_bytes(plist)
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



SUFFIXED = f"{OLD_LABEL_PREFIX}.codeteam-jj-buildq"
HERE, OTHER = True, False


@pytest.mark.parametrize(
    "plists,prints,exit_code,targets,kept",
    [
        pytest.param({f"{SUFFIXED}.plist": (SUFFIXED, HERE)}, [113], 0, [OLD_LABEL, SUFFIXED, OLD_LABEL, LABEL], [],
                     id="suffixed-retired"),
        pytest.param({f"{SUFFIXED}.plist": (SUFFIXED, OTHER)}, [113], 0, [OLD_LABEL, OLD_LABEL, LABEL],
                     [f"{SUFFIXED}.plist"], id="other-checkout-left"),
        pytest.param({f"{OLD_LABEL}.plist": (OLD_LABEL, OTHER), f"{SUFFIXED}.plist": (SUFFIXED, OTHER)}, [113], 0,
                     [OLD_LABEL, OLD_LABEL, LABEL], [f"{SUFFIXED}.plist"], id="derived-other-checkout-retired"),
        pytest.param({"old-runner.plist": (SUFFIXED, HERE)}, [113], 0, [OLD_LABEL, SUFFIXED, OLD_LABEL, LABEL], [],
                     id="file-named-apart-removed"),
        pytest.param({f"{SUFFIXED}.plist": (SUFFIXED, HERE)}, [113, 0], 1, [OLD_LABEL, SUFFIXED], [],
                     id="suffixed-still-loaded"),
        pytest.param({"old-runner.plist": (SUFFIXED, HERE)}, [113, 0], 1, [OLD_LABEL, SUFFIXED], [],
                     id="file-named-apart-still-loaded"),
    ],
)
def test_install_retires_suffixed_old_job(plists, prints, exit_code, targets, kept, ports, tmp_path, capsys):
    root = tmp_path / "checkout"
    agents = tmp_path / "Library" / "LaunchAgents"
    ports.files.ensure_folder(agents)
    plist = agents / f"{LABEL}.plist"
    for name, (label, here) in plists.items():
        program = (root if here else tmp_path / "other") / "bin" / "codeteam-buildq"
        ports.files.write_atomic(agents / name, plistlib.dumps({"Label": label, "ProgramArguments": ["python3", str(program)]}))
    fake = installation(ports, SUFFIXED, dict(prints=prints))
    new_plist_at_bootout = observe_retirement(ports, plist)

    output = install_message(install_module.install, ports, exit_code == 1)
    assert capsys.readouterr() == ("", "")
    assert [f"gui/{ports.uid}/{label}" for action, label in fake.actions if action == "bootout"] == [f"gui/1234/{t}" for t in targets]
    assert {name: ports.files.exists(agents / name) for name in plists} == {name: name in kept for name in plists}
    # The retire-first bootouts (all but shared reinstall's last two on success) come before the new plist exists.
    assert not any(new_plist_at_bootout[:len(targets) - (0 if exit_code else 2)])
    assert (ports.files.exists(plist) and ports.files.info(plist).is_file) == (exit_code == 0)
    if exit_code:
        assert SUFFIXED in output
        assert not ports.files.exists(root / "run")

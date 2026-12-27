# codechi:test zit
"""Tests for the watchdog's launchd install, seen through a fake launchctl: the old-prefix job retired first, a refusal
that writes no plist while that job stays loaded, then its plist and its exit, with no plist left, on a reason from
shared's reinstall. Shared's own steps are proved in zone/tests/test_launchd.py."""
import plistlib

import pytest
from dan.buildq.watchdog.install import install
from dan.model.errors import InstallFailed
from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
from dan.model.jobs import PREFIX as LABEL_PREFIX
from dan.testing.buildq import install_message, installation, observe_retirement

LABEL = f"{LABEL_PREFIX}.codeteam-watchdog"
OLD_LABEL = f"{OLD_LABEL_PREFIX}.codeteam-watchdog"
ERROR = "Bootstrap failed: 5: Input/output error"


RETIRED = ["bootout", "print", "bootout", "print", "bootout", "print"]
RETIRE_TARGETS = [f"gui/1234/{OLD_LABEL}", f"gui/1234/{OLD_LABEL}", f"gui/1234/{LABEL}"]
NEW_PLIST_BYTES = b"running job plist, not to be touched"


@pytest.mark.parametrize(
    "answers,fails,printed,steps,targets,sleeps,old_plist_exists,new_plist_before,new_plist_exists,agents_exist",
    [
        pytest.param(dict(prints=[113]), False, [f"installed {LABEL}"], RETIRED + ["bootstrap"], RETIRE_TARGETS,
                     [], False, None, True, True, id="unloaded"),
        pytest.param(dict(prints=[113]), False, [f"installed {LABEL}"], RETIRED + ["bootstrap"], RETIRE_TARGETS,
                     [], False, None, True, False, id="missing-launchagents"),
        pytest.param(dict(bootstraps=[(5, ERROR), (5, ERROR)]), True, [LABEL, ERROR],
                     RETIRED + ["bootstrap", "bootstrap"], RETIRE_TARGETS, None, False, None, False, True,
                     id="bootstrap-fails-twice"),
        pytest.param(dict(prints=[113]), False, [f"installed {LABEL}"], RETIRED + ["bootstrap"], RETIRE_TARGETS,
                     [], True, None, True, True, id="old-plist-removed"),
        pytest.param(dict(prints=[0]), True, [LABEL, "still loaded"], ["bootout", "print"],
                     [f"gui/1234/{OLD_LABEL}"], [], True, None, False, True, id="old-still-loaded"),
        pytest.param(dict(prints=[0]), True, [LABEL, "still loaded"], ["bootout", "print"],
                     [f"gui/1234/{OLD_LABEL}"], [], True, NEW_PLIST_BYTES, True, True, id="refused-keeps-new-plist"),
    ],
)
def test_install(answers, fails, printed, steps, targets, sleeps, old_plist_exists, new_plist_before,
                 new_plist_exists, agents_exist, tmp_path, ports):
    root = tmp_path / "checkout"
    fake = installation(ports, LABEL, answers)
    agents = tmp_path / "Library" / "LaunchAgents"
    if agents_exist:
        ports.files.ensure_folder(agents)
    old_plist = agents / f"{OLD_LABEL}.plist"
    if old_plist_exists:
        ports.files.write_atomic(old_plist, "old job")
    plist = agents / f"{LABEL}.plist"
    if new_plist_before is not None:
        ports.files.write_atomic(plist, new_plist_before)
    output = install_message(install, ports, fails)
    assert [action for action, _ in fake.actions] == steps
    assert [f"gui/{ports.uid}/{label}" for action, label in fake.actions if action == "bootout"] == targets
    assert not ports.files.exists(old_plist)
    for token in printed:
        assert token in output
    if sleeps is not None:
        assert ports.clock.monotonic() == sum(sleeps)
    assert (ports.files.exists(plist) and ports.files.info(plist).is_file) == new_plist_exists
    assert (ports.files.exists(root / "run") and ports.files.info(root / "run").is_dir) == (steps[-1] == "bootstrap")
    if new_plist_before is not None:
        assert ports.files.read_bytes(plist) == new_plist_before
    elif new_plist_exists:
        values = plistlib.loads(ports.files.read_bytes(plist))
        assert "~" not in str(values)
        expected = {
            "Label": LABEL,
            "ProgramArguments": [str(root / "bin" / "codeteam-watchdog")],
            "StartInterval": 300,
            "RunAtLoad": True,
            "ProcessType": "Interactive",
            "StandardOutPath": str(root / "run" / "watchdog.log"),
            "StandardErrorPath": str(root / "run" / "watchdog.log"),
            "EnvironmentVariables": {"PATH": f"/opt/homebrew/bin:{ports.home}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"},
        }
        assert values == expected


SUFFIXED = f"{OLD_LABEL_PREFIX}.codeteam-jj-watchdog"
HERE, OTHER = True, False


@pytest.mark.parametrize(
    "plists,prints,fails,targets,kept",
    [
        pytest.param({f"{SUFFIXED}.plist": (SUFFIXED, HERE)}, [113], False, [OLD_LABEL, SUFFIXED, OLD_LABEL, LABEL],
                     [], id="suffixed-retired"),
        pytest.param({f"{SUFFIXED}.plist": (SUFFIXED, OTHER)}, [113], False, [OLD_LABEL, OLD_LABEL, LABEL],
                     [f"{SUFFIXED}.plist"], id="other-checkout-left"),
        pytest.param({f"{OLD_LABEL}.plist": (OLD_LABEL, OTHER), f"{SUFFIXED}.plist": (SUFFIXED, OTHER)}, [113], False,
                     [OLD_LABEL, OLD_LABEL, LABEL], [f"{SUFFIXED}.plist"], id="derived-other-checkout-retired"),
        pytest.param({"old-watchdog.plist": (SUFFIXED, HERE)}, [113], False, [OLD_LABEL, SUFFIXED, OLD_LABEL, LABEL],
                     [], id="file-named-apart-removed"),
        pytest.param({f"{SUFFIXED}.plist": (SUFFIXED, HERE)}, [113, 0], True, [OLD_LABEL, SUFFIXED], [],
                     id="suffixed-still-loaded"),
        pytest.param({"old-watchdog.plist": (SUFFIXED, HERE)}, [113, 0], True, [OLD_LABEL, SUFFIXED], [],
                     id="file-named-apart-still-loaded"),
    ],
)
def test_install_retires_suffixed_old_job(plists, prints, fails, targets, kept, tmp_path, ports):
    root = tmp_path / "checkout"
    fake = installation(ports, SUFFIXED, dict(prints=prints))
    agents = tmp_path / "Library" / "LaunchAgents"
    ports.files.ensure_folder(agents)
    plist = agents / f"{LABEL}.plist"
    for name, (label, here) in plists.items():
        program = (root if here else tmp_path / "other") / "bin" / "codeteam-watchdog"
        ports.files.write_atomic(agents / name, plistlib.dumps({"Label": label, "ProgramArguments": [str(program)]}))
    new_plist_at_bootout = observe_retirement(ports, plist)

    output = install_message(install, ports, fails)
    assert [f"gui/{ports.uid}/{label}" for action, label in fake.actions if action == "bootout"] == [f"gui/1234/{t}" for t in targets]
    assert {name: ports.files.exists(agents / name) for name in plists} == {name: name in kept for name in plists}
    # The retire-first bootouts (all but shared reinstall's last two on success) come before the new plist exists.
    assert not any(new_plist_at_bootout[:len(targets) - (2 if not fails else 0)])
    assert (ports.files.exists(plist) and ports.files.info(plist).is_file) != fails
    if fails:
        assert SUFFIXED in output
        assert not ports.files.exists(root / "run")


@pytest.mark.parametrize("refused", [True, False])
def test_launchd_arguments_and_error(ports, refused, capsys):
    from unittest.mock import patch

    from dan.model.queue import ReinstallResult

    agents = ports.home / "Library/LaunchAgents"
    plist = agents / f"{LABEL}.plist"
    failure = ReinstallResult(False, "distinctive failure")
    with (patch.object(ports.launchd, "retire_old_label", return_value=not refused) as retire,
          patch.object(ports.launchd, "reinstall", return_value=failure) as reinstall,
          pytest.raises(InstallFailed) as failure_info):
        install(ports)
    assert capsys.readouterr() == ("", "")
    retire.assert_called_once_with(LABEL, agents)
    assert not ports.files.exists(plist)
    err = str(failure_info.value)
    if refused:
        reinstall.assert_not_called()
        assert err == f"{LABEL} not installed: {OLD_LABEL} is still loaded after its bootout"
    else:
        reinstall.assert_called_once_with(LABEL, plist)
        assert err == f"{LABEL} not installed: distinctive failure"

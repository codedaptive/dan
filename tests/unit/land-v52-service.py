#!/opt/homebrew/bin/python3 -u
"""Landing launchd service contracts; install runs shared's real reinstall with launchctl and sleep faked.
The integration tests join real launchd adapters and plist files with isolated OS callbacks.
This file exceeds 150 lines because the install and status/remove tables share LaunchctlCommands.
"""
import importlib.machinery
import importlib.util
import os
import plistlib
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from dan.fakes.launchd import LaunchctlCommands

setup = importlib.import_module("land-v55-setup")

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")
ROOT = Path(__file__).resolve().parents[2]
cl = setup.load_entry("cl_service", run={"stdout": "", "stderr": "", "returncode": 0})


# refused: the old job's bootout fails and launchctl print still finds it loaded (SPEC-launchd-labels 3.2); the new
# plist is then removed, or in refused-existing given back the bytes it had before the install.
@pytest.mark.parametrize("case,loaded", [("fresh", 0), ("over-old-job", 1), ("refused", 2),
                                         ("refused-existing", 2)])
def test_service_install(tmp_path, monkeypatch, capsys, case, loaded):
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\n')
    team = cl.Team(str(manifest))
    agents = tmp_path / "Library/LaunchAgents"
    agents.mkdir(parents=True)
    old = "com.bob.codeteam-land.sample"
    new = "com.codeteam.codeteam-land.sample"
    if case != "fresh":
        (agents / f"{old}.plist").write_text("")
    if case == "refused-existing":
        (agents / f"{new}.plist").write_bytes(b"existing plist\x00bytes")
    fake = LaunchctlCommands(loaded={old: loaded}, failed_bootouts={old} if case.startswith("refused") else ())
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(cl.services.subprocess, "run", fake.run)
    monkeypatch.setattr("time.sleep", fake.sleep)
    monkeypatch.setattr(cl.os, "getuid", lambda: 501)
    exit_code = 0
    try:
        cl.cmd_service(team, SimpleNamespace(action="install"))
    except SystemExit as exc:
        exit_code = exc.code
    stderr = capsys.readouterr().err
    bootstraps = [event[1][-1] for event in fake.events if event[0] == "run" and event[1][1] == "bootstrap"]
    if case.startswith("refused"):
        assert exit_code == 1
        assert old in stderr
        if case == "refused-existing":
            assert (agents / f"{new}.plist").exists()
            assert (agents / f"{new}.plist").read_bytes() == b"existing plist\x00bytes"
        else:
            assert not (agents / f"{new}.plist").exists()
        assert str(agents / f"{new}.plist") not in bootstraps
    else:
        assert exit_code == 0
        if case == "fresh":
            assert {p.name for p in agents.iterdir()} == {
                "com.codeteam.codeteam-land.sample.plist",
                "com.codeteam.codeteam-recheck.sample.plist",
                "com.codeteam.codeteam-validate.sample.plist",
            }
            assert set(bootstraps) == {str(agents / name) for name in (
                "com.codeteam.codeteam-land.sample.plist",
                "com.codeteam.codeteam-recheck.sample.plist",
                "com.codeteam.codeteam-validate.sample.plist")}
        else:
            assert not (agents / f"{old}.plist").exists()
            assert (agents / f"{new}.plist").exists()
            assert str(agents / f"{new}.plist") in bootstraps
            assert fake.events.index(("run", ["launchctl", "bootout", f"gui/501/{old}"])) < fake.events.index(
                ("run", ["launchctl", "bootstrap", "gui/501", str(agents / f"{new}.plist")]))


@pytest.mark.parametrize("action,loaded,expected,plists", [
    pytest.param("status", {"com.bob.codeteam-land.sample": 1},
                 "com.bob.codeteam-land.sample: state = running", {}, id="status-old"),
    pytest.param("status", {"com.bob.codeteam-land.sample": 1, "com.codeteam.codeteam-land.sample": 1},
                 "com.codeteam.codeteam-land.sample: state = running", {}, id="status-both"),
    pytest.param("status", {}, "com.codeteam.codeteam-land.sample: not loaded", {}, id="status-neither"),
    pytest.param("status", {}, "com.bob.codeteam-land.sample: not loaded",
                 {"com.bob.codeteam-land.sample.plist": b""}, id="status-old-installed"),
    pytest.param("status", {"com.bob.codeteam-land.sample": 1, "com.codeteam.codeteam-land.sample": 1},
                 "com.bob.codeteam-land.sample: state = running",
                 {"legacy-land.plist": plistlib.dumps({"Label": "com.bob.codeteam-land.sample",
                                                       "ProgramArguments": ["/bin/true"]})},
                 id="status-old-installed-both-loaded"),
    pytest.param("remove", {"com.bob.codeteam-land.sample": 1}, None,
                 {"com.bob.codeteam-land.sample.plist": b""}, id="remove-old"),
    pytest.param("status", {"com.bob.codeteam-land.sample": 1},
                 "com.codeteam.codeteam-land.sample: not loaded",
                 {"com.codeteam.codeteam-land.sample.plist": b""}, id="status-new-installed"),
    pytest.param("remove", {}, None,
                 {"legacy-land.plist": plistlib.dumps({"Label": "com.bob.codeteam-land.sample",
                                                       "ProgramArguments": ["/bin/true"]})},
                 id="remove-old-by-label"),
])
def test_service_status_remove(tmp_path, monkeypatch, capsys, action, loaded, expected, plists):
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\n')
    agents = tmp_path / "Library/LaunchAgents"
    agents.mkdir(parents=True)
    for name, contents in plists.items():
        (agents / name).write_bytes(contents)
    fake = LaunchctlCommands(loaded=loaded)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(cl.services.subprocess, "run", fake.run)
    monkeypatch.setattr("time.sleep", fake.sleep)
    monkeypatch.setattr(cl.os, "getuid", lambda: 501)
    cl.cmd_service(cl.Team(str(manifest)), SimpleNamespace(action=action))
    if action == "status":
        assert capsys.readouterr().out.splitlines()[0] == expected
    else:
        for name in plists:
            assert not (agents / name).exists()
        assert ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.sample"]) in fake.events


def test_imports_launchd_from_own_checkout():
    with tempfile.TemporaryDirectory() as tmp:
        share = Path(tmp) / "share"
        share.mkdir()
        (share / "codeteam_launchd.py").write_text("DECOY = True\n")
        decoy = Path(tmp) / "lib" / "dan" / "program"
        decoy.mkdir(parents=True)
        (decoy.parent / "__init__.py").touch()
        (decoy / "__init__.py").touch()
        (decoy / "services.py").write_text("DECOY = True\n")
        cwd = os.getcwd()
        try:
            os.chdir(tmp)
            with (patch.dict(sys.modules), patch.object(sys, "path", list(sys.path)),
                  patch.object(sys, "path_importer_cache", {})):
                sys.path.insert(0, str(decoy.parents[1]))
                for key in list(sys.modules):
                    if key == "dan" or key.startswith("dan.") or key == "codeteam_launchd":
                        sys.modules.pop(key)
                loader = importlib.machinery.SourceFileLoader(
                    "cl_service_checkout_test", str(ROOT / "bin" / "codeteam-land"))
                spec = importlib.util.spec_from_loader(loader.name, loader)
                module = importlib.util.module_from_spec(spec)
                with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
                    loader.exec_module(module)
                assert Path(module.services.__file__).resolve() == ROOT / "lib/dan/program/services.py"
                assert not hasattr(module.services, "DECOY")
        finally:
            os.chdir(cwd)


def test_launchd_reinstall_delegates_to_shared_module():
    fake = LaunchctlCommands()
    run, sleep = fake.run, fake.sleep
    plist = Path("/tmp/sample.plist")
    from dan.model.queue import ReinstallResult
    from dan.adapters.launchd import Launchctl
    result = ReinstallResult(False, "fake reason from shared module")
    with patch.object(Launchctl, "reinstall", return_value=result) as reinstall:
        service = cl.services.launchctl(501, run=run, sleep=sleep, poll_s=0.5, retry_s=1.5)
        reason = service.reinstall("sample", plist).reason
    assert reason == "fake reason from shared module"
    assert (service.domain, service.poll_s, service.retry_s) == ("gui/501", 0.5, 1.5)
    reinstall.assert_called_once_with("sample", plist)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

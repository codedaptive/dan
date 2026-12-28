# codechi:test rit
"""Landing launchd service contracts; install runs shared's real reinstall with launchctl and sleep faked.
The integration tests join real launchd adapters and plist files with isolated OS callbacks.
This file exceeds 150 lines because the install and status/remove tables share LaunchctlCommands.
"""
from dan.program import services
from dan.program.landing import open_landing
import os
import plistlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.fakes.launchd import LaunchctlCommands
from dan.model.process import Result
from entry_team import ROOT

pytestmark = pytest.mark.program


@pytest.fixture
def cl():
    with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/isolated-agent"):
        return open_landing(ROOT / "bin")


def configure(cl, monkeypatch, home, fake):
    def launch(argv, **kwargs):
        result = fake.run(argv, **kwargs)
        return Result(result.returncode, result.stdout.encode(), result.stderr.encode())

    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(cl.proc, "run", launch)
    monkeypatch.setattr(cl, "launchd", services.launchctl(501, run=fake.run, sleep=fake.sleep))
    monkeypatch.setattr(cl, "uid", 501)


# refused: the old job's bootout fails and launchctl print still finds it loaded (SPEC-launchd-labels 3.2); the new
# plist is then removed, or in refused-existing given back the bytes it had before the install.
@pytest.mark.skipif(sys.platform != "darwin", reason="launchd service jobs run on macOS only")
@pytest.mark.parametrize("case,loaded", [("fresh", 0), ("over-old-job", 1), ("refused", 2),
                                         ("refused-existing", 2)])
def test_service_install(cl, tmp_path, monkeypatch, capsys, case, loaded):
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\n')
    team = cl.team(str(manifest))
    agents = tmp_path / "Library/LaunchAgents"
    agents.mkdir(parents=True)
    old = "com.bob.codeteam-land.sample"
    new = "com.codeteam.codeteam-land.sample"
    if case != "fresh":
        (agents / f"{old}.plist").write_text("")
    if case == "refused-existing":
        (agents / f"{new}.plist").write_bytes(b"existing plist\x00bytes")
    fake = LaunchctlCommands(loaded={old: loaded}, failed_bootouts={old} if case.startswith("refused") else ())
    configure(cl, monkeypatch, tmp_path, fake)
    exit_code = 0
    try:
        cl.dispatch()[1]["service"](team, SimpleNamespace(action="install"))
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
                "com.codeteam.codeteam-validate.sample.plist",
            }
            assert set(bootstraps) == {str(agents / name) for name in (
                "com.codeteam.codeteam-land.sample.plist",
                "com.codeteam.codeteam-validate.sample.plist")}
        else:
            assert not (agents / f"{old}.plist").exists()
            assert (agents / f"{new}.plist").exists()
            assert str(agents / f"{new}.plist") in bootstraps
            assert fake.events.index(("run", ["launchctl", "bootout", f"gui/501/{old}"])) < fake.events.index(
                ("run", ["launchctl", "bootstrap", "gui/501", str(agents / f"{new}.plist")]))


@pytest.mark.skipif(sys.platform != "darwin", reason="launchd service jobs run on macOS only")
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
def test_service_status_remove(cl, tmp_path, monkeypatch, capsys, action, loaded, expected, plists):
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\n')
    agents = tmp_path / "Library/LaunchAgents"
    agents.mkdir(parents=True)
    for name, contents in plists.items():
        (agents / name).write_bytes(contents)
    fake = LaunchctlCommands(loaded=loaded)
    configure(cl, monkeypatch, tmp_path, fake)
    cl.dispatch()[1]["service"](cl.team(str(manifest)), SimpleNamespace(action=action))
    if action == "status":
        assert capsys.readouterr().out.splitlines()[0] == expected
    else:
        for name in plists:
            assert not (agents / name).exists()
        assert ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.sample"]) in fake.events


def test_imports_launchd_from_own_checkout(cl):
    from dan.adapters.launchd import Launchctl

    assert Path(services.__file__).resolve() == ROOT / "lib/dan/program/services.py"
    assert isinstance(cl.launchd, Launchctl)


def test_launchd_reinstall_delegates_to_shared_module(cl):
    fake = LaunchctlCommands()
    run, sleep = fake.run, fake.sleep
    plist = Path("/tmp/sample.plist")
    from dan.model.queue import ReinstallResult
    from dan.adapters.launchd import Launchctl
    result = ReinstallResult(False, "fake reason from shared module")
    with patch.object(Launchctl, "reinstall", return_value=result) as reinstall:
        service = services.launchctl(501, run=run, sleep=sleep, poll_s=0.5, retry_s=1.5)
        reason = service.reinstall("sample", plist).reason
    assert reason == "fake reason from shared module"
    assert (service.domain, service.poll_s, service.retry_s) == ("gui/501", 0.5, 1.5)
    reinstall.assert_called_once_with("sample", plist)

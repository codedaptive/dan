# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.runners.service import cmd_service
from dan.landing.validation.local_load import local_load
from dan.program.landing import _configure_ssh, landing_ports


POSIX_SSH = (
    "'/opt/team bin/codeteam-own' /usr/bin/timeout 900 ssh -o ConnectTimeout=20 "
    "-o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes"
)
WINDOWS_SSH = (
    "ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
    "-o ServerAliveCountMax=4 -o BatchMode=yes"
)


@pytest.mark.parametrize(
    "getuid, expected",
    [
        pytest.param(None, None, id="no-getuid"),
        pytest.param(lambda: 4242, 4242, id="callable-getuid"),
    ],
)
def test_landing_ports_uid(tmp_path, getuid, expected):
    assert landing_ports(tmp_path, getuid=getuid).uid == expected


@pytest.mark.parametrize(
    "os_name, inherited, expected",
    [
        pytest.param("posix", None, POSIX_SSH, id="posix-empty"),
        pytest.param("posix", POSIX_SSH, POSIX_SSH, id="posix-existing"),
        pytest.param("nt", None, WINDOWS_SSH, id="windows-empty"),
        pytest.param("nt", WINDOWS_SSH, WINDOWS_SSH, id="windows-existing"),
        pytest.param("nt", POSIX_SSH, WINDOWS_SSH, id="windows-inherited-posix"),
        pytest.param(
            "nt",
            "ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes -o StrictHostKeyChecking=no",
            "ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes -o StrictHostKeyChecking=no",
            id="windows-custom-kept",
        ),
        pytest.param(
            "posix",
            "'/opt/team bin/codeteam-own' /usr/bin/timeout 900 ssh -o BatchMode=yes -i /keys/id",
            "'/opt/team bin/codeteam-own' /usr/bin/timeout 900 ssh -o BatchMode=yes -i /keys/id",
            id="posix-custom-kept",
        ),
    ],
)
def test_configure_ssh(os_name, inherited, expected):
    ports = SimpleNamespace(here=Path("/opt/team bin"))
    environ = {} if inherited is None else {"GIT_SSH_COMMAND": inherited}
    _configure_ssh(ports, environ=environ, os_name=os_name)
    assert environ["GIT_SSH_COMMAND"] == expected
    assert ports.own == "/opt/team bin/codeteam-own"


@pytest.mark.parametrize(
    "getloadavg, expected",
    [
        pytest.param(None, None, id="no-getloadavg"),
        pytest.param(lambda: (1.5, 1.25, 1.0), 1.5, id="one-minute"),
    ],
)
def test_local_load(getloadavg, expected):
    assert local_load(getloadavg) == expected


@pytest.mark.parametrize(
    "system, uid",
    [
        pytest.param("win32", None, id="win32"),
        pytest.param("linux", 501, id="linux"),
        pytest.param("darwin", None, id="darwin-no-uid"),
    ],
)
def test_cmd_service_platform(system, uid):
    emitted = []
    stderr = object()
    ports = SimpleNamespace(
        uid=uid,
        emit=lambda msg, file: emitted.append((msg, file)),
        stderr=lambda: stderr,
    )
    with pytest.raises(SystemExit) as exc:
        cmd_service(ports, None, SimpleNamespace(action="install"), system=system)
    assert exc.value.code == 1
    assert emitted == [("service: launchd jobs run on macOS only", stderr)]

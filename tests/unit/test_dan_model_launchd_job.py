# codechi:test zut
import plistlib
from pathlib import Path

import pytest

from dan.model.launchd_job import launchd_job


@pytest.mark.parametrize(
    "inputs, expected",
    [
        pytest.param(
            {
                "label": "com.codeteam.herdr.demo",
                "arguments": ["/usr/local/bin/herdr", "server", "--session", "demo"],
                "home": "/Users/u",
                "path_tail": "/usr/local/bin:/usr/bin",
                "env": {"HOME": "/Users/u", "PATH": "/usr/local/bin:/usr/bin", "LANG": "en_US.UTF-8"},
                "keys": {"StandardInPath": "/dev/null", "StandardOutPath": "/tmp/herdr.log",
                         "StandardErrorPath": "/tmp/herdr.log", "WorkingDirectory": "/Users/u", "RunAtLoad": True},
            },
            {
                "Label": "com.codeteam.herdr.demo",
                "ProgramArguments": ["/usr/local/bin/herdr", "server", "--session", "demo"],
                "EnvironmentVariables": {"HOME": "/Users/u", "LANG": "en_US.UTF-8",
                                         "PATH": "/opt/homebrew/bin:/Users/u/.local/bin:/usr/local/bin:/usr/bin"},
                "StandardInPath": "/dev/null", "StandardOutPath": "/tmp/herdr.log",
                "StandardErrorPath": "/tmp/herdr.log", "WorkingDirectory": "/Users/u",
                "RunAtLoad": True, "ProcessType": "Interactive",
            },
            id="panes",
        ),
        pytest.param(
            {
                "label": "com.codeteam.dan.demo.login",
                "arguments": ["/usr/bin/python3", "/app/v2/bin/codeteam2", "up", "/app/teams/demo.toml",
                              "--resume", "--if-was-up"],
                "home": Path("/Users/u"), "keys": {"RunAtLoad": True},
            },
            {
                "Label": "com.codeteam.dan.demo.login",
                "ProgramArguments": ["/usr/bin/python3", "/app/v2/bin/codeteam2", "up", "/app/teams/demo.toml",
                                     "--resume", "--if-was-up"],
                "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/Users/u/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"},
                "ProcessType": "Interactive", "RunAtLoad": True,
            },
            id="login_agents",
        ),
        pytest.param(
            {
                "label": "com.codeteam.codeteam-buildq",
                "arguments": ["/usr/bin/python3", "/app/bin/codeteam-buildq", "--standby"],
                "home": "/Users/u", "path_lead": ["/Users/u/.cargo/bin"], "env": {"HOME": "/Users/u"},
                "keys": {"RunAtLoad": True, "KeepAlive": True, "StandardOutPath": "/app/run/buildq.log",
                         "StandardErrorPath": "/app/run/buildq.log"},
            },
            {
                "Label": "com.codeteam.codeteam-buildq",
                "ProgramArguments": ["/usr/bin/python3", "/app/bin/codeteam-buildq", "--standby"],
                "EnvironmentVariables": {"HOME": "/Users/u",
                                         "PATH": "/Users/u/.cargo/bin:/opt/homebrew/bin:/Users/u/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"},
                "ProcessType": "Interactive", "RunAtLoad": True, "KeepAlive": True,
                "StandardOutPath": "/app/run/buildq.log", "StandardErrorPath": "/app/run/buildq.log",
            },
            id="buildq_install",
        ),
    ],
)
def test_launchd_job(inputs, expected):
    assert plistlib.dumps(launchd_job(**inputs)) == plistlib.dumps(expected)

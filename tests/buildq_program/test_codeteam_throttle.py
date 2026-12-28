# codechi:test zut
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("cores", "load", "expected"),
    [
        pytest.param(None, None, [], id="sysctl-absent"),
        pytest.param("fail", None, [], id="sysctl-failing"),
        pytest.param("abc", "{ 9.40 2.50 2.00 }", [], id="nonnumeric-cores"),
        pytest.param("8", "{ 3.10 2.50 2.00 }", [], id="load-below-cores"),
        pytest.param("2", "{ 9.40 2.50 2.00 }", ["-n 15 -p 101", "-n 15 -p 105"], id="load-at-or-above-cores"),
    ],
)
def test_codeteam_throttle(tmp_path, cores, load, expected):
    stub = tmp_path / "stub"
    stub.mkdir()
    commands = {
        "id": "printf '501\\n'\n",
        "ps": "printf '%s\\n' '101 0 501 /usr/bin/rustc' '102 20 501 cargo' "
              "'103 0 0 rustc' '104 0 501 vim' '105 5 501 clang'\n",
        "renice": "printf '%s\\n' \"$*\" >> \"$RENICE_LOG\"\n",
    }
    if cores == "fail":
        commands["sysctl"] = "echo 'sysctl: unknown oid' >&2\nexit 1\n"
    elif cores is not None:
        commands["sysctl"] = (
            f"case \"$2\" in\n  hw.logicalcpu) printf '%s\\n' '{cores}' ;;\n"
            f"  vm.loadavg) printf '%s\\n' '{load}' ;;\nesac\n"
        )
    for name, body in commands.items():
        executable = stub / name
        executable.write_text("#!/bin/sh\n" + body)
        executable.chmod(0o700)
    log = tmp_path / "renice.log"
    result = subprocess.run(
        ["/bin/bash", Path(__file__).resolve().parents[2] / "bin/codeteam-throttle"],
        capture_output=True, text=True,
        env=dict(PATH="/usr/bin:/bin", HOME=str(tmp_path),
                 CODETEAM_THROTTLE_PATH=f"{stub}:/usr/bin:/bin", RENICE_LOG=str(log)),
    )
    assert result.returncode == 0
    assert result.stderr == ""
    assert (log.read_text().splitlines() if log.exists() else []) == expected

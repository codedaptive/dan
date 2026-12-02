"""old_prefix_labels: the old-prefix jobs (Label and plist path) in a LaunchAgents folder that run one program,
whatever their suffix."""
from pathlib import Path
import plistlib
import runpy

import pytest


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
SETUP["load_watchdog"]()
old_prefix_labels = SETUP["module"]("old_prefix_labels").old_prefix_labels

PROGRAM = "/checkout/bin/codeteam-buildq"


def job(label, program=PROGRAM):
    return plistlib.dumps({"Label": label, "ProgramArguments": ["python3", program, "--standby"]})


@pytest.mark.parametrize("files,expected", [
    pytest.param({"a.plist": job("com.bob.codeteam-jj-buildq")}, [("com.bob.codeteam-jj-buildq", "a.plist")], id="suffixed"),
    pytest.param({"b.plist": job("com.bob.codeteam-buildq"), "a.plist": job("com.bob.x-buildq")},
                 [("com.bob.x-buildq", "a.plist"), ("com.bob.codeteam-buildq", "b.plist")],
                 id="name-order"),
    pytest.param({"old-runner.plist": job("com.bob.codeteam-jj-buildq")},
                 [("com.bob.codeteam-jj-buildq", "old-runner.plist")], id="file-named-apart"),
    pytest.param({"a.plist": job("com.bob.codeteam-buildq", "/other/bin/codeteam-buildq")}, [], id="other-checkout"),
    pytest.param({"a.plist": job("com.codeteam.codeteam-buildq")}, [], id="new-prefix"),
    pytest.param({"a.plist": job("com.bobby.codeteam-buildq")}, [], id="prefix-without-dot"),
    pytest.param({"a.plist": plistlib.dumps({"ProgramArguments": [PROGRAM]})}, [], id="no-label"),
    pytest.param({"a.plist": b"not a plist"}, [], id="malformed"),
    pytest.param({"a.plist": plistlib.dumps(["com.bob.codeteam-buildq", PROGRAM])}, [], id="not-a-dict"),
])
def test_old_prefix_labels(files, expected, tmp_path):
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    assert old_prefix_labels(Path(PROGRAM), tmp_path) == [(label, tmp_path / name) for label, name in expected]

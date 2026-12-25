# codechi:test zit
"""Owned glob expansion limits the child command to matching paths."""
import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_test_one import cmd_test_one


@pytest.mark.parametrize("owns,expected,code", [
    ("pkg:sh*", ["pkg", "shpkg/tests/a.sh"], 0),
    ("pkg:ba*", ["pkg", "bad"], 1),
    ("pkg:nomatch*", ["pkg"], 0),
    ("pkg/", ["pkg/"], 0),
])
def test_owned_globs(checkout, owns, expected, code):
    checkout.write("pkg/test_ok.py", "")
    checkout.write("bad/test_bad.py", "")
    checkout.write("shpkg/tests/a.sh", "")
    p = checkout.ports
    p.env.update({env_name("CODETEAM_OWNS"): owns, "ZONE_PYTHON": "py3"})
    targets = []

    def run(call):
        path = call.argv[-1]
        targets.append(path)
        return 0, Result(1, b"1 failed\n") if path == "bad" else Result(0, b"1 passed\n")

    p.proc.programs.update(py3=run, bash=run)
    assert checkout.run(cmd_test_one, ".").returncode == code
    assert targets == expected

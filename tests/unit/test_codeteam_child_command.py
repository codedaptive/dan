"""The child pytest command and environment, including by-name selection."""
import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
spec = importlib.util.spec_from_file_location("codeteam_child_command", ROOT / "share" / "codeteam_child_command.py")
module = importlib.util.module_from_spec(spec)
dont_write_bytecode = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = dont_write_bytecode

KEPT = {"CODETEAM_HOME": "/ct", "CODETEAM_BUILD_JOBS": "4", "CODETEAM_BUILDQ_TICKET": "t1", "CODETEAM_LANDING": "1",
        "CODETEAM_TEST_GROUP": "integration", "CODETEAM_RIT_SELECTOR": "rit_", "HOME": "/h", "PATH": "/bin"}
DROPPED = {"CODETEAM_MANIFEST": "/live/team.toml", "CODETEAM_OWNS": "a", "HERDR_PANE": "p", "MAKEFLAGS": "-j",
           "MFLAGS": "-s", "MAKELEVEL": "1", "MAKEOVERRIDES": "DIR=x", "DIR": "x"}
PLAIN = ["py3", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
KINDS = [*PLAIN, "-p", "codeteam_kinds_pytest", "--codeteam-kind=integration"]


@pytest.mark.parametrize("environ,group,kinds,expected_command,expected_env,check_unchanged", [
    pytest.param({**KEPT, **DROPPED}, "unit", False, PLAIN, KEPT, True, id="kept-and-dropped"),
    pytest.param({**KEPT, "PYTEST_ADDOPTS": "-k foo"}, "unit", False, None, KEPT, False, id="drop-addopts"),
    pytest.param({**KEPT, "PYTEST_ADDOPTS": ""}, "unit", False, PLAIN, KEPT, False, id="empty-addopts"),
    pytest.param({**KEPT, "PYTEST_ADDOPTS": " \t\n"}, "unit", False, PLAIN, KEPT, False, id="blank-addopts"),
    pytest.param({"PYTEST_ADDOPTS": "-k 'foo or bar' -x"}, "unit", False,
                 [*PLAIN, "-k", "foo or bar", "-x"], None, False, id="split-addopts"),
    pytest.param({**KEPT, **DROPPED}, "integration", True, KINDS,
                 {**KEPT, "PYTHONPATH": str(ROOT / "share")}, False, id="kinds"),
    pytest.param({**KEPT, "PYTEST_ADDOPTS": "-k foo"}, "integration", True, None,
                 {**KEPT, "PYTHONPATH": str(ROOT / "share")}, False, id="kinds-drops-addopts"),
    pytest.param({"PYTEST_ADDOPTS": "-k 'foo or bar' -x"}, "integration", True,
                 [*KINDS, "-k", "foo or bar", "-x"], None, False, id="kinds-addopts-last"),
    pytest.param({**KEPT, **DROPPED, "PYTEST_ADDOPTS": "-k foo"}, "unit", False, None, KEPT, True,
                 id="addopts-no-mutation"),
])
def test_child_command(environ, group, kinds, expected_command, expected_env, check_unchanged, capsys):
    original = dict(environ)
    command, env = module.child_command(environ, "py3", group, kinds)
    if expected_command is not None:
        assert command == expected_command
    if expected_env is not None:
        assert env == expected_env
    if check_unchanged:
        assert environ == original
    output = capsys.readouterr().out
    if kinds:
        assert "CODETEAM_KINDS_BY_NAME=1" in output
        assert "only tests named integration" in output
        assert "an unnamed test is a ZUT, unit run only" in output
    else:
        assert output == ""

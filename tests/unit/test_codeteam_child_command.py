# codechi:test zut
"""The child pytest command and environment, including by-name selection."""
from pathlib import Path

import pytest

import dan.zone.selection as module


ROOT = Path(__file__).resolve().parents[2]

KEPT = {"CODETEAM_HOME": "/ct", "CODETEAM_BUILD_JOBS": "4", "CODETEAM_BUILDQ_TICKET": "t1", "CODETEAM_LANDING": "1",
        "CODETEAM_SLOT_TICKET": "t1", "CODETEAM_TEST_GROUP": "integration", "CODETEAM_RIT_SELECTOR": "rit_",
        "HOME": "/h", "PATH": "/bin"}
DROPPED = {"CODETEAM_MANIFEST": "/live/team.toml", "CODETEAM_OWNS": "a", "HERDR_PANE": "p", "MAKEFLAGS": "-j",
           "MFLAGS": "-s", "MAKELEVEL": "1", "MAKEOVERRIDES": "DIR=x", "DIR": "x"}
PLAIN = ["py3", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
KINDS = ["py3", "bin/zone-pytest", *PLAIN[3:], "--codeteam-kind=integration"]


@pytest.mark.parametrize("environ,group,kinds,expected_command,expected_env,check_unchanged", [
    pytest.param({**KEPT, **DROPPED}, "unit", False, PLAIN, KEPT, True, id="kept-and-dropped"),
    pytest.param({**KEPT, "PYTEST_ADDOPTS": ""}, "unit", False, PLAIN, KEPT, False, id="empty-addopts"),
    pytest.param({"PYTEST_ADDOPTS": "-k 'foo or bar' -x"}, "unit", False,
                 [*PLAIN, "-k", "foo or bar", "-x"], None, False, id="split-addopts"),
    pytest.param({**KEPT, **DROPPED}, "integration", True, KINDS,
                 KEPT, False, id="kinds"),
    pytest.param({"PYTEST_ADDOPTS": "-k 'foo or bar' -x"}, "integration", True,
                 [*KINDS, "-k", "foo or bar", "-x"], None, False, id="kinds-addopts-last"),
    pytest.param({**KEPT, **DROPPED, "PYTEST_ADDOPTS": "-k foo"}, "unit", False, None, KEPT, True,
                 id="addopts-no-mutation"),
    pytest.param({"ZONE_TEST_KEY_VARS": "HERDR_APP_REAL_IDS HERDR_APP_HOME", "HERDR_APP_REAL_IDS": "1",
                  "HERDR_APP_HOME": "/app"}, "unit", False, PLAIN,
                 {"ZONE_TEST_KEY_VARS": "HERDR_APP_REAL_IDS HERDR_APP_HOME", "HERDR_APP_REAL_IDS": "1",
                  "HERDR_APP_HOME": "/app"}, False, id="key-vars-listed-kept"),
    pytest.param({"ZONE_TEST_KEY_VARS": "HERDR_APP_REAL_IDS HERDR_APP_HOME", "HERDR_APP_REAL_IDS": "1",
                  "HERDR_APP_HOME": "/app", "HERDR_APP": "x", "HERDR_PANE": "p", "CODETEAM_OWNS": "a"}, "unit", False, PLAIN,
                 {"ZONE_TEST_KEY_VARS": "HERDR_APP_REAL_IDS HERDR_APP_HOME", "HERDR_APP_REAL_IDS": "1",
                  "HERDR_APP_HOME": "/app"}, False, id="key-vars-unlisted-dropped"),
    pytest.param({"ZONE_TEST_KEY_VARS": "MAKEFLAGS DIR", "MAKEFLAGS": "-j", "DIR": "x"}, "unit", False, PLAIN,
                 {"ZONE_TEST_KEY_VARS": "MAKEFLAGS DIR"}, False, id="key-vars-drop-wins"),
])
def test_child_command(environ, group, kinds, expected_command, expected_env, check_unchanged, capsys):
    original = dict(environ)
    command, env = module.child_command(environ, "py3", group, kinds, emit=print, kind_runner="bin/zone-pytest")
    if expected_command is not None:
        assert command == expected_command
    if expected_env is not None:
        assert env == expected_env
    if check_unchanged:
        assert environ == original
    output = capsys.readouterr().out
    if kinds:
        assert "CODETEAM_KINDS_BY_NAME=1" in output
        assert "--codeteam-kind=integration" in command
    else:
        assert output == ""

# codechi:test zut
"""The child pytest command and environment, including by-name selection."""
from pathlib import Path

import pytest

import dan.zone.selection as module
from dan.paths.env_name import env_name


ROOT = Path(__file__).resolve().parents[2]

KEPT = {env_name("CODETEAM_HOME"): "/ct", env_name("CODETEAM_BUILD_JOBS"): "4",
        env_name("CODETEAM_BUILDQ_TICKET"): "t1", env_name("CODETEAM_LANDING"): "1",
        env_name("CODETEAM_TEST_GROUP"): "integration", env_name("CODETEAM_RIT_SELECTOR"): "rit_",
        "HOME": "/h", "PATH": "/bin"}
DROPPED = {"CCDAN_HOME": "/other", "CCDAN_BUILD_JOBS": "8", "CCDAN_BUILDQ_TICKET": "t2", "CCDAN_LANDING": "2",
           "CCDAN_TEST_GROUP": "unit", "CCDAN_RIT_SELECTOR": "other_",
           "CCDAN_MANIFEST": "/other/team.toml", "CCDAN_OWNS": "a", "CCDAN_X": "x",
           env_name("CODETEAM_MANIFEST"): "/live/team.toml", env_name("CODETEAM_X"): "x",
           env_name("CODETEAM_SESSION"): "session", "HERDR_PANE": "p", "MAKEFLAGS": "-j", "MFLAGS": "-s",
           "MAKELEVEL": "1", "MAKEOVERRIDES": "DIR=x", "DIR": "x"}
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


@pytest.mark.parametrize("environ,expected", [
    ({"CODETEAM_OWNS": "pkg/a:pkg/b"}, [("pkg/a", True), ("pkg/b", True)]),
    ({"CCDAN_OWNS": "pkg/a"}, None),
])
def test_dir_paths(tmp_path, environ, expected):
    for name in ("pkg/a", "pkg/b"):
        (tmp_path / name).mkdir(parents=True)
    result = module.dir_paths(".", tmp_path, environ,
                              matches=lambda root, pattern: [str(p.relative_to(root)) for p in root.glob(pattern)],
                              canonical=Path.resolve, emit=lambda _: None)
    assert result == expected

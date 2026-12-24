import pytest

from dan.paths.cli import main


@pytest.mark.parametrize("argv, environ, expected_exit, expected_stdout", [
    pytest.param(["install-root"], {"HOME": "/home/u"}, 0, "/home/u/devlop/team-ccdan/design/ccdan\n", id="install-root-default"),
    pytest.param(["install-root"], {"HOME": "/home/u", "CODETEAM_INSTALL_ROOT": "~/elsewhere"}, 0, "/home/u/elsewhere\n", id="install-root-override"),
    pytest.param(["install-root"], {"HOME": "/home/u/", "CODETEAM_INSTALL_ROOT": "~/elsewhere"}, 0, "/home/u/elsewhere\n", id="install-root-home-trailing-slash"),
    pytest.param(["install-root"], {"HOME": "/", "CODETEAM_INSTALL_ROOT": "~/x"}, 0, "/x\n", id="install-root-home-root"),
    pytest.param(["team-name"], {"CODETEAM_MANIFEST": "/t/teams/dan.toml"}, 0, "dan\n", id="team-name-manifest"),
    pytest.param(["team-name"], {}, 0, "ccdan\n", id="team-name-default"),
    pytest.param(["bogus"], {}, 2, "", id="bogus"),
    pytest.param([], {}, 2, "", id="missing-command"),
])
def test_main(argv, environ, expected_exit, expected_stdout, capsys):
    assert main(argv, environ) == expected_exit
    assert capsys.readouterr().out == expected_stdout

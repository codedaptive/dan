import pytest

from dan.paths.install_root import install_root
from dan.paths.team_name import team_name


@pytest.mark.parametrize("env, expected", [
    pytest.param({}, "/home/u/devlop/team-ccdan/design/ccdan", id="default"),
    pytest.param({"CODETEAM_INSTALL_ROOT": "/opt/codeteam"}, "/opt/codeteam", id="override"),
    pytest.param({"CODETEAM_INSTALL_ROOT": "  \t"}, "/home/u/devlop/team-ccdan/design/ccdan", id="blank"),
    pytest.param({"CODETEAM_INSTALL_ROOT": "~/elsewhere"}, "/home/u/elsewhere", id="expand-override"),
    pytest.param({"CCDAN_INSTALL_ROOT": "/opt/old"}, "/home/u/devlop/team-ccdan/design/ccdan", id="ccdan-key-ignored"),
])
def test_install_root(env, expected):
    expand = lambda p: "/home/u" + p[1:] if p.startswith("~") else p
    assert install_root(env, expand) == expected


@pytest.mark.parametrize("env, expected", [
    pytest.param({}, "ccdan", id="default"),
    pytest.param({"CODETEAM_MANIFEST": "/Users/x/devlop/team-dan/design/dan/teams/other-team.toml"}, "other-team", id="manifest"),
    pytest.param({"CODETEAM_MANIFEST": "  \t"}, "ccdan", id="blank"),
    pytest.param({"CODETEAM_TEAM": "other-team"}, "ccdan", id="team-ignored"),
    pytest.param({"CCDAN_MANIFEST": "/t/new.toml"}, "ccdan", id="ccdan-key-ignored"),
])
def test_team_name(env, expected):
    assert team_name(env) == expected

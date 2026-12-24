# codechi:test zut
import pytest

from dan.manifest.landing import jin2, jin_explicitly_off, jin_off_team_tree
from dan.manifest.reader import runs_ccjin, uses_jin
from dan.model.errors import ManifestError


def test_ccjin_info():
    from dan.manifest.ccjin_info import CCJIN_INFO

    assert CCJIN_INFO == frozenset({"--help", "-h", "--version", "-V"})


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, False, id="no-land"),
    pytest.param({"land": {}}, False, id="no-jin-key"),
    pytest.param({"land": {"jin": 2}}, True, id="jin-integer-two"),
    pytest.param({"land": {"jin": 1}}, False, id="jin-integer-one"),
    pytest.param({"land": {"jin": "2"}}, False, id="jin-string-two"),
    pytest.param({"land": {"jin": True}}, False, id="jin-true"),
    pytest.param({"land": {"jin": 0, "root_files": ["jin.toml"]}}, False, id="jin-zero-overrides-root-files"),
    pytest.param({"land": {"root_files": ["jin.toml"]}}, False, id="jin-absent-with-jin-toml"),
])
def test_jin2(manifest, expected):
    assert jin2(manifest) is expected


class LandingTeam:
    def __init__(self, land, roots):
        self.m = {"land": land}
        self.roots = roots

    def c(self, key, default=None):
        return self.roots if key == "root_files" else default


@pytest.mark.parametrize("land,roots,expected", [
    pytest.param({"jin": 0}, ["jin.toml"], False, id="jin-zero-with-jin-toml"),
    pytest.param({"jin": 1}, ["jin.toml"], False, id="jin-one-with-jin-toml"),
    pytest.param({"jin": 2}, ["jin.toml"], True, id="jin-two-with-jin-toml"),
    pytest.param({}, ["jin.toml"], False, id="jin-absent-with-jin-toml"),
])
def test_runs_ccjin(land, roots, expected):
    assert runs_ccjin(LandingTeam(land, roots)) is expected


@pytest.mark.parametrize("land,expected", [
    pytest.param({"jin": 0, "root_files": ["jin.toml"]}, False, id="jin-zero-with-jin-toml"),
    pytest.param({"jin": 1, "root_files": ["jin.toml"]}, False, id="jin-one-with-jin-toml"),
    pytest.param({"jin": 2}, True, id="jin-two"),
    pytest.param({"root_files": ["jin.toml"]}, False, id="jin-absent-with-jin-toml"),
    pytest.param({}, False, id="jin-absent-no-jin-toml"),
    pytest.param({"jin": 1}, False, id="jin-one-no-jin-toml"),
    pytest.param({"jin": 3}, False, id="jin-three-no-jin-toml"),
])
def test_uses_jin(land, expected):
    assert uses_jin({"land": land}) is expected


@pytest.mark.parametrize("team,expected", [
    pytest.param({"land": {"jin": 0}}, True, id="jin-zero"),
    pytest.param({"land": {"jin": 0, "root_files": ["jin.toml"]}}, True, id="jin-zero-with-jin-toml"),
    pytest.param({"land": {"jin": 2}}, False, id="jin-two"),
    pytest.param({"land": {}}, False, id="no-jin-key"),
    pytest.param({}, False, id="no-land"),
    pytest.param(None, False, id="team-none"),
    pytest.param([], False, id="team-list"),
    pytest.param("x", False, id="team-string"),
    pytest.param({"land": {"jin": False}}, False, id="jin-false"),
    pytest.param({"land": {"jin": "0"}}, False, id="jin-string-zero"),
    pytest.param({"land": {"jin": 0.0}}, False, id="jin-float-zero"),
    pytest.param({"land": 0}, False, id="land-not-table"),
    pytest.param({"land": {"root_files": ["jin.toml"]}}, False, id="jin-absent-with-jin-toml"),
])
def test_jin_explicitly_off(team, expected):
    assert jin_explicitly_off(team) is expected


@pytest.mark.parametrize("team,folder,team_root,expected", [
    pytest.param({"land": {"jin": 0}}, "/t/team", "/t/team", True, id="root"),
    pytest.param({"land": {"jin": 0}}, "/t/team/zwt/shared", "/t/team", True, id="below-root"),
    pytest.param({"land": {"jin": 0}}, "/t/other", "/t/team", False, id="outside"),
    pytest.param({"land": {"jin": 0}}, "/t/team2", "/t/team", False, id="sibling-prefix"),
    pytest.param({"land": {"jin": 0}}, "/t/team", None, False, id="no-root"),
    pytest.param({"land": {"jin": 0}}, "t/team/zwt", "", False, id="empty-root"),
    pytest.param({"land": {"jin": 0}}, "t/team/zwt", "t/team", ManifestError, id="relative-root"),
    pytest.param({"land": {"jin": 0}}, None, "/t/team", False, id="folder-none"),
    pytest.param({"land": {"jin": 0}}, 3, "/t/team", False, id="folder-integer"),
    pytest.param({"land": {"jin": 0}}, "/t/team", 3, False, id="root-integer"),
    pytest.param({"land": {"jin": 2}}, "/t/team/zwt/shared", "/t/team", False, id="jin-two"),
    pytest.param({"land": {}}, "/t/team/zwt/shared", "/t/team", False, id="no-jin-key"),
    pytest.param({"land": {"jin": False}}, "/t/team/zwt/shared", "/t/team", False, id="jin-false"),
])
def test_jin_off_team_tree(team, folder, team_root, expected):
    if expected is ManifestError:
        with pytest.raises(ManifestError):
            jin_off_team_tree(team, folder, team_root)
    else:
        assert jin_off_team_tree(team, folder, team_root) is expected

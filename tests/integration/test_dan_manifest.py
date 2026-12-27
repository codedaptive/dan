# codechi:test zit
"""Manifest input is supplied by the caller, including manifests read from Git."""
import tomllib

import pytest

from dan.manifest.reader import loads, runs_ccjin, uses_jin
from dan.manifest.runtime import runtime_settings


@pytest.mark.parametrize("binary", [False, True])
def test_team_tables(binary):
    source = '''product = "café"
repo = "~/repo"
mode = "lab"
[seats]
coordinator = "Lead"
[[lanes]]
path = "code/"
owns = ["docs"]
[[lanes]]
glob = "lib/*"
[land]
enabled = true
v55 = false
[v2]
poll_s = 0.5
[extra]
preserved = 1
'''
    assert loads(source.encode() if binary else source) == {
        "product": "café", "repo": "~/repo", "mode": "lab", "seats": {"coordinator": "Lead"},
        "lanes": [{"path": "code/", "owns": ["docs"]}, {"glob": "lib/*"}],
        "land": {"enabled": True, "v55": False}, "v2": {"poll_s": 0.5}, "extra": {"preserved": 1},
    }


def test_partial_manifest():
    assert loads("") == {}
    assert loads('product = "sample"') == {"product": "sample"}


@pytest.mark.parametrize("source,error", [("a = [", tomllib.TOMLDecodeError), (b"\xff", UnicodeDecodeError)])
def test_bad_input(source, error):
    with pytest.raises(error):
        loads(source)


@pytest.mark.parametrize("team,expected", [
    ({}, False), ({"land": True}, False), ({"land": {"root_files": ["other.toml"]}}, False),
    ({"land": {"root_files": ["other.toml", "jin.toml"]}}, False), ({"land": {"jin": 2}}, True),
])
def test_jin_marker(team, expected):
    assert uses_jin(team) is expected


def test_runtime_defaults():
    assert runtime_settings({}, "1h") == {
        "herdr_session": "codeteam", "swap_idle_min": 20, "blocked_alert_min": 2, "poll_s": 2,
        "gather_s": 30, "warm_s": 3300, "idle_exit_min": 60, "idle_mode": "compact", "typing_guard": True,
        "draft_alert_min": 10, "patrol_min": 30, "mirror_min": 60, "mail_in_first_prompt": True,
        "retry_watchdog": True, "save_push": False, "save_push_reason": "save_push off",
    }


def test_runtime_overrides():
    cfg = {"idle_exit_h": 0.5, "warm_s": 0, "gather_s": 0, "idle_mode": "clear",
           "retry_watchdog": False, "mirror_min": "2.5", "other": "ignored"}
    settings = runtime_settings(cfg, "5m")
    assert settings["idle_exit_min"] == 30
    assert settings["warm_s"] == settings["gather_s"] == 0
    assert settings["idle_mode"] == "clear"
    assert settings["retry_watchdog"] is False
    assert settings["mirror_min"] == 2.5
    assert "other" not in settings


def test_runtime_bad_number():
    with pytest.raises(ValueError):
        runtime_settings({"poll_s": "never"}, "1h")


@pytest.mark.parametrize("root,landing,session", [
    ({}, "~/devlop/team-file", "~/devlop/product-team"),
    ({"worktree_root": ""}, "~/devlop/team-file", ""),
    ({"worktree_root": "~/custom"}, "~/custom", "~/custom"),
])
def test_worktree_defaults(root, landing, session):
    from dan.manifest.reader import landing_root, session_root

    team = {"product": "product", **root}
    assert landing_root(team, "file") == landing
    assert session_root(team) == session


def test_guard_marker():
    assert uses_jin({"land": {"jin": 2}}, strict=True)
    assert not uses_jin({"land": {"root_files": ["jin.toml"]}}, strict=True)
    assert not uses_jin({"land": False}, strict=True)
    with pytest.raises(AttributeError):
        uses_jin({"land": True}, strict=True)


class _LandingTeam:
    def __init__(self, m, roots):
        self.m, self._roots = m, roots

    def c(self, key, default=None):
        return self._roots if key == "root_files" else default


@pytest.mark.parametrize("land,roots,expected", [
    pytest.param({"jin": 0, "root_files": ["jin.toml"]}, ["jin.toml"], False, id="jin-zero-is-off"),
    pytest.param({"jin": 2}, [], True, id="jin-two-is-on"),
    pytest.param({}, ["jin.toml"], False, id="no-jin-key-ignores-root-files"),
    pytest.param({}, [], False, id="no-jin-key-no-root-file"),
])
def test_runs_ccjin_master_switch(land, roots, expected):
    assert runs_ccjin(_LandingTeam({"land": land}, roots)) is expected


def test_uses_jin_zero_is_off_with_jin_toml():
    assert not uses_jin({"land": {"jin": 0, "root_files": ["jin.toml"]}}, strict=True)

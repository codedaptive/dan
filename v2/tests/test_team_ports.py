# codechi:test rit
"""Live settings and concurrent state through in-memory ports."""
import datetime as dt
import re

import pytest

from dan.model.errors import ManifestError
from dan.team.seat_list_ids import seat_list_ids
from dan.team.team import Team
from dan.testing.team import SAVE_PUSH_OFF


def test_live_settings(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, cap="9"), SAVE_PUSH_OFF)
    files = team.ports.files
    assert team.cap == 9
    team.data.manifest["max_awake_lanes"] = 5
    cap = team.home / "max-awake-lanes"
    files.write_text(cap, "invalid")
    assert team.cap == 5
    files.write_text(cap, "2 lanes")
    assert team.cap == 2
    team.cfg["cap"] = 7
    assert team.cap == 7
    assert not team.halted() and not team.held("a")
    files.ensure_folder(team.home / "held")
    files.write_text(team.home / "held/a", "")
    files.write_text(team.home / "HALTED", "")
    assert team.halted() and team.held("a") and not team.held("b")


def test_team_requires_save_push_answer(tmp_path, team_inputs):
    inputs = team_inputs(tmp_path, cfg={"save_push": True})
    with pytest.raises(TypeError, match="save_push_answer"):
        Team(*inputs)


@pytest.mark.parametrize("cfg,answer,expected,reason", [
    pytest.param({"save_push": True}, (None, False, "local remote origin: /srv/r.git"),
                 False, "local remote origin: /srv/r.git", id="answer-off-wins-over-cfg-on"),
    pytest.param({}, ("git@host:r.git", True, "network remote origin: git@host:r.git"),
                 True, "network remote origin: git@host:r.git", id="answer-on-wins-over-cfg-off"),
])
def test_team_save_push_answer(tmp_path, team_inputs, cfg, answer, expected, reason):
    team = Team(*team_inputs(tmp_path, cfg=cfg), save_push_answer=answer)
    assert team.save_push is expected
    assert team.save_push_reason == reason


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"disk": {"budget_gb": 50}}, 50.0, id="good-value"),
    pytest.param({}, None, id="absent"),
    pytest.param({"disk": {"budget_gb": "lots"}}, ManifestError, id="bad-value"),
])
def test_disk_budget_at_open(tmp_path, team_inputs, manifest, expected):
    if expected is ManifestError:
        with pytest.raises(ManifestError, match=re.escape("[disk] budget_gb")):
            Team(*team_inputs(tmp_path, manifest=manifest), SAVE_PUSH_OFF)
        return
    team = Team(*team_inputs(tmp_path, manifest=manifest), SAVE_PUSH_OFF)
    if expected is None:
        assert team.disk_budget_gb is None
    else:
        assert isinstance(team.disk_budget_gb, float)
        assert team.disk_budget_gb == expected


@pytest.mark.parametrize("value", [
    pytest.param("x", id="nonempty-string"),
    pytest.param("", id="empty-string"),
    pytest.param([], id="empty-list"),
])
def test_v2_must_be_a_table_before_launch_folder(tmp_path, team_inputs, value):
    inputs = team_inputs(tmp_path, manifest={"v2": value})
    with pytest.raises(ManifestError, match=re.escape("[v2] must be a table")):
        Team(*inputs, SAVE_PUSH_OFF)
    assert not inputs[2].files.exists(tmp_path / "v2" / "launch")


def test_state_lock_and_update(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path), SAVE_PUSH_OFF)
    files = team.ports.files
    files.write_text(team.state_path(), "{broken")
    assert team.load_state() == {}
    team.update_state("alpha", {"status": "idle"})
    before = files.info(team.state_path()).inode
    lock = team.dir / "state.lock"
    with pytest.raises(ValueError), team.state_lock():
        assert files.lock(lock, timeout=0) is None
        raise ValueError()
    token = files.lock(lock, timeout=0)
    assert token is not None
    files.unlock(token)
    team.update_state("alpha", {"wake_requested": 3})
    assert files.info(team.state_path()).inode != before
    assert team.load_state() == {"alpha": {"status": "idle", "wake_requested": 3}}


def test_channel_line(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path), SAVE_PUSH_OFF)
    team.mirror_to_channel_log("general", "Orc", "NOTE", "A", "  two\n words ")
    stamp = dt.datetime.fromtimestamp(team.ports.clock.now())
    assert team.ports.files.read_text(team.data.general) == f"{stamp:%Y-%m-%d %H:%M} | Orc | NOTE A | two words\n"


def test_lists_match_launch_overlays(tmp_path, team_inputs):
    var = "CLAUDE_CODE_TASK_LIST_ID"
    team = Team(*team_inputs(tmp_path, lanes=["alpha"], assistants={"design": {"role": "Designer"}},
                             cfg={"status_lists": True, "session_env": {
                                 "Coord-alpha": {var: "first"}, "fixture-alpha": {var: "{root}/list"},
                                 "Orc-Fixture": {var: ""}}}), SAVE_PUSH_OFF)
    assert seat_list_ids(team) == {"alpha": f"{tmp_path}/list", "design": "fixture-milestones"}
    assert team.keep_awake() == {"orc", "design"}
    assert team.resolve_recipient("unknown", "coord-alpha").key == "alpha"
    assert team.resolve_recipient(None, None).key == "orc"
    assert team.is_user(" The User ")


def test_default_log_receives_installer_failure_once(tmp_path, team_inputs):
    lines = []
    team = Team(*team_inputs(tmp_path, log=lines.append, record=ValueError("bad TOML")), SAVE_PUSH_OFF)
    assert team.approve_dirs() == 0
    assert lines == ["trust: installer record not read, no trust entries written: ValueError: bad TOML"]
    assert not team.ports.files.exists(team.settings.claude_json)

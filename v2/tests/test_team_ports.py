# codechi:test rit
"""Live settings and concurrent state through in-memory ports."""
import datetime as dt

import pytest

from dan.team.seat_list_ids import seat_list_ids
from dan.team.team import Team


def test_live_settings(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, cap="9"))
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


def test_state_lock_and_update(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}))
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
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}))
    team.mirror_to_channel_log("general", "Orc", "NOTE", "A", "  two\n words ")
    stamp = dt.datetime.fromtimestamp(team.ports.clock.now())
    assert team.ports.files.read_text(team.data.general) == f"{stamp:%Y-%m-%d %H:%M} | Orc | NOTE A | two words\n"


def test_lists_match_launch_overlays(tmp_path, team_inputs):
    var = "CLAUDE_CODE_TASK_LIST_ID"
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, lanes=["alpha"], assistants={"design": {"role": "Designer"}},
                             cfg={"status_lists": True, "session_env": {
                                 "Coordinator-alpha": {var: "first"}, "fixture-alpha": {var: "{root}/list"},
                                 "Orchestrator": {var: ""}}}))
    assert seat_list_ids(team) == {"alpha": f"{tmp_path}/list", "design": "fixture-milestones"}
    assert team.keep_awake() == {"orc", "design"}
    assert team.resolve_recipient("unknown", "coordinator-alpha").key == "alpha"
    assert team.resolve_recipient(None, None).key == "orc"
    assert team.is_user(" The User ")


def test_default_log_receives_installer_failure_once(tmp_path, team_inputs):
    lines = []
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, log=lines.append, record=ValueError("bad TOML")))
    assert team.approve_dirs() == 0
    assert lines == ["trust: installer record not read, no trust entries written: ValueError: bad TOML"]
    assert not team.ports.files.exists(team.settings.claude_json)

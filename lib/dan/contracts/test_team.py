# codechi:test zit
"""Seat data and launch rules required of both implementations."""
from dataclasses import replace
import json
import re

import pytest

from dan.model.team import LaunchTarget
from dan.ports.team import SeatSource


def test_session_inputs(sessions, tmp_path):
    """The program fixture loads the session modules and opens a disposable team from its manifest."""
    ports, _, _ = sessions()
    seats: SeatSource = ports.seats
    team = seats.team_json()
    root = tmp_path / "base"
    assert seats.data.root == root and seats.data.home == root / "team"
    assert seats.data.workcrews == root / "workcrews"
    assert seats.inbox("orc") == root / "design/Orc-Fixture/ledger/inbox"
    assert seats.inbox("alpha") == root / "workcrews/alpha/ledger/inbox"
    assert seats.inbox("Other") == root / "team/inboxes/Other"
    assert seats.data.staff == ("orc", "Helper")
    assert set(seats.data.assistants) == {"Helper", "Other"}
    assert team["lanes"]["alpha"]["path"] == "pkg/alpha"
    orc = seats.launch_target(team, "orc", "previous")
    assert isinstance(orc, LaunchTarget)
    assert orc.display == "Orc-Fixture" and orc.role == root / "team/roles/orc.md"
    assert orc.cwd == tmp_path / "repo" and orc.session_dir == root / "design/Orc-Fixture"
    slug = re.sub("[^A-Za-z0-9]", "-", str(orc.cwd))
    assert orc.transcript == tmp_path / ".claude/projects" / slug / "previous.jsonl"
    assert orc.claude_bin
    helper = seats.launch_target(team, "Helper")
    assert helper.cwd == orc.cwd and helper.session_dir == root / "design/Helper"
    lane = seats.launch_target(team, "alpha")
    assert lane.cwd == lane.session_dir == root / "workcrews/alpha"
    assert lane.display == "Coord-alpha"
    paths = seats.lane_paths("alpha", team["lanes"]["alpha"])
    assert paths.ledger == lane.cwd and paths.worktree == lane.cwd / "fixture-exchange-alpha"
    assert paths.exchange == root / "exchange/fixture-integration-exchange"
    with pytest.raises(KeyError):
        seats.launch_target(team, "absent")


@pytest.mark.parametrize("key,agent,model,effort", [
    ("orc", "agent", "model", "high"), ("Helper", "helper", "alternate", "low"),
    ("alpha", "worker", "lane-model", "medium")])
def test_launch_order(sessions, tmp_path, key, agent, model, effort):
    ports, _, _ = sessions()
    seats = ports.seats
    target = seats.launch_target(seats.team_json(), key)
    config = seats.launch_config(key, target)
    assert config.flags == ["--agent", agent, "--model", model, "--effort", effort,
                            "--permission-mode", "acceptEdits", "--setting-sources", "project,local",
                            "--strict-mcp-config"]
    environment = config.settings["autoMode"]["environment"]
    assert environment[0] == "$defaults" and len(environment) == 5
    assert "bin/codeteam-land" in environment[3]
    assert config.settings["promptCacheTtl"] == "1h"
    assert config.settings["autoMemoryDirectory"] == str(target.session_dir / "ledger/memory/auto")
    assert config.settings.get("autoCompactWindow") == (123456 if key == "orc" else None)
    assert config.path_head[0].endswith("/bin") and config.mcp_file.name == "mcp.json"
    rows = config.exports
    assert {"CODETEAM_SESSION", "CODETEAM_HOME", "CODETEAM_MANIFEST", "CODETEAM_CTX_WINDOW",
            "CODETEAM_MODEL", "CODETEAM_EFFORT"} <= {name for name, _ in rows}
    assert ("CODETEAM_SESSION", key) in rows
    assert ("CODETEAM_MODEL", model) in rows
    assert ("CODETEAM_EFFORT", effort) in rows
    assert ("CODETEAM_CTX_WINDOW", "61728" if key == "orc" else "100000") in rows
    assert ("EXAMPLE", str(tmp_path / "base")) in rows
    assert ("TEAM_HOME", str(tmp_path / "base/team/work")) in rows
    assert ("TEAM_ROOT", str(tmp_path / "base/bin")) in rows
    assert [v for k, v in rows if k == "BASH_DEFAULT_TIMEOUT_MS"] == ["123"]
    assert [v for k, v in rows if k == "GIT_AUTHOR_NAME"] == ["original", target.display]
    assert [v for k, v in rows if k == "JJ_CONFIG"] == [None]
    assert [v for k, v in rows if k == "PATH"] == ["/opt/homebrew/bin:$HOME/.local/bin:$PATH",
                                                   f"{config.path_head[0]}:$PATH"]
    tail = rows[rows.index(("JJ_CONFIG", None)) - 1:]
    assert tail[:2] == [("PATH", f"{config.path_head[0]}:$PATH"), ("JJ_CONFIG", None)]
    if key == "alpha":
        assert tail[2:5] == [("CODETEAM_ZONE", "pkg/alpha"), ("ZONE_TEST", "make check"),
                             ("CODETEAM_OWNS", "pkg/a:pkg/b")]
        assert [k for k, _ in tail[5:]] == ["CODETEAM_EXCHANGE", "CODETEAM_SWT", "MAKEFILES"]
    else:
        assert len(tail) == 2


def test_pre_v55_and_live_lanes(sessions, tmp_path):
    ports, _, _ = sessions(v55=False)
    seats = ports.seats
    team = seats.team_json()
    target = seats.launch_target(team, "alpha")
    paths = seats.lane_paths("alpha", team["lanes"]["alpha"])
    assert paths.worktree == paths.ledger and target.cwd == paths.worktree / "pkg/alpha"
    rows = seats.launch_config("alpha", target).exports
    assert [v for k, v in rows if k == "JJ_CONFIG"] == ["/ignored"]
    team["lanes"]["alpha"]["workdir"] = "~/changed"
    assert seats.team_json() != team
    ports.files.write_text(seats.data.home / "team.json", json.dumps(team))
    assert seats.launch_target(seats.team_json(), "alpha").cwd == tmp_path / "changed"


def test_enabled_without_v55_key(sessions):
    ports, _, _ = sessions(v55=None)
    seats, files = ports.seats, ports.files
    zone = seats.data.root / "zwt/alpha"
    files.ensure_folder(zone / ".claude")
    files.write_text(zone / ".git", "gitdir: elsewhere\n")
    files.write_text(zone / ".claude/.gitignore", "*\n")
    target = seats.launch_target(seats.team_json(), "alpha")
    assert target.cwd == zone
    rows = seats.launch_config("alpha", target).exports
    assert [v for k, v in rows if k == "JJ_CONFIG"] == [None]


def test_session_machine(sessions, tmp_path, monkeypatch):
    ports, settings, _ = sessions()
    monkeypatch.setenv("CT_LANE_CAP", "99")
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", "~/changed.json")
    assert settings.lane_cap == "7" and settings.claude_json == tmp_path / "custom.json"
    assert settings.install_record["exists"] is False
    assert ports.files.expanduser("~/x") == str(tmp_path / "x")


def test_session_roles(sessions):
    ports, _, _ = sessions(v55=False)
    ports.seats.render_roles({"lanes": {}})
    assert ports.files.read_text(ports.seats.data.home / "roles/orc.md").strip()


def test_session_warning(sessions):
    ports, _, warnings_sent = sessions()
    ports.log("trust: record unavailable")
    assert warnings_sent() == ["trust: record unavailable"]


def test_model_override_and_empty_flags(sessions):
    ports, _, _ = sessions()
    seats = ports.seats
    target = seats.launch_target(seats.team_json(), "alpha")
    config = seats.launch_config("alpha", replace(target, agent="", mode="", model="gpt-local"))
    assert config.flags == ["--model", "gpt-local", "--effort", "medium",
                            "--setting-sources", "project,local", "--strict-mcp-config"]
    assert ("CLAUDE_CODE_MAX_CONTEXT_TOKENS", "400000") in config.exports
    assert ("CODETEAM_CTX_WINDOW", "200000") in config.exports
    assert ("CODETEAM_MODEL", "gpt-local") in config.exports


def test_missing_team_json(sessions):
    ports, _, _ = sessions()
    home = ports.seats.data.home
    ports.files.remove(home / "team.json")
    with pytest.raises(SystemExit) as error:
        ports.seats.team_json()
    assert str(error.value) == f"no team at {home}; run codeteam init first"

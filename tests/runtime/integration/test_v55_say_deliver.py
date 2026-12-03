import json
import os

import pytest


@pytest.fixture
def say_team(runtime_codeteam, monkeypatch, tmp_path):
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_", "JJ_")) or key == "SSH_AUTH_SOCK":
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    manifest = tmp_path / "example.toml"
    manifest.write_text(
        'product = "example"\nbase = "main"\norc_name = "Orc-Example"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "example"))}\n'
        'links = ["other"]\n'
        '[[lanes]]\nname = "procio"\n'
        '[[lanes]]\nname = "cli"\n'
        '[[assistants]]\nname = "Kong"\ntier = "exchange"\n'
        '[[assistants]]\nname = "Designer"\ntier = "design"\n'
    )
    peer_manifest = tmp_path / "other.toml"
    peer_manifest.write_text(
        'product = "other"\nbase = "main"\n'
        f'repo = {json.dumps(str(tmp_path / "other-repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "other"))}\n'
    )
    team = runtime_codeteam.Team(manifest)
    peer = runtime_codeteam.Team(peer_manifest)
    team.team_file.parent.mkdir(parents=True)
    team.team_file.write_text(json.dumps({"lanes": {"procio": {}, "cli": {}}}))
    return team, peer


@pytest.mark.parametrize(
    "channel,sender,to,expected",
    [
        pytest.param("lane", "Designer", "Kong", {"Kong", "procio", "orc"}, id="lane-named-assistant"),
        pytest.param("lane", "Designer", "coord-cli", {"cli", "procio", "orc"}, id="lane-coordinator-other-lane"),
        pytest.param("lane", "Coord-procio", "Kong", {"Kong", "orc"}, id="lane-sender-excluded"),
        pytest.param("assistant", "Coord-procio", "Kong", {"Kong", "Designer", "orc"}, id="assistant-named-assistant"),
        pytest.param("general", "Designer", "kong", {"orc", "Kong"}, id="general-assistant-lowercase"),
        pytest.param("general", "Kong", "coord-procio", {"orc", "procio"}, id="general-coordinator-lowercase"),
        pytest.param("general", "orc-example", "Kong", {"Kong"}, id="general-orc-sender-lowercase"),
        pytest.param("lane", "Designer", "KONG", {"Kong", "procio", "orc"}, id="lane-assistant-uppercase"),
        pytest.param("lane", "Designer", "orc-example", {"procio", "orc"}, id="lane-orc-lowercase"),
        pytest.param("lane", "kong", "Kong", {"procio", "orc"}, id="lane-named-sender-lowercase"),
        pytest.param("general", "Orc-Example", "all", {"Kong", "Designer"}, id="general-all"),
        pytest.param("link", "Orc-Example", "Kong", {"other-orc"}, id="link-peer-only"),
    ],
)
def test_post_delivers_to_sessions(runtime_codeteam, say_team, tmp_path, channel, sender, to, expected):
    team, peer = say_team
    channels = {
        "lane": team.lane_channel("procio"),
        "assistant": team.assistant_channel("Designer"),
        "general": team.general,
        "link": team.link_channel("other"),
    }
    inboxes = {name: team.inbox(name) for name in ("orc", "procio", "cli", "Kong", "Designer")}
    inboxes["other-orc"] = peer.inbox("orc")

    runtime_codeteam.post(team, channels[channel], sender, "READY", to, "message")

    actual = {path for path in tmp_path.rglob("inbox") if path.is_dir() and any(p.is_file() for p in path.iterdir())}
    assert actual == {inboxes[name] for name in expected}

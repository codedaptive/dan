import json
import os
import re
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest


@pytest.fixture
def link_sandbox(runtime_codeteam, monkeypatch, tmp_path):
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_")) or key == "SSH_AUTH_SOCK":
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_MAIL_FORWARDED", "1")
    monkeypatch.setenv("CODETEAM_SESSION", "parent-session")
    tool = tmp_path / "tool"
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", tool)
    (tool / "share").mkdir(parents=True)
    (tool / "share/codeteam_mail_route.py").symlink_to(
        Path(__file__).resolve().parents[3] / "share/codeteam_mail_route.py")
    stub = tool / "v2/bin/codeteam2"
    stub.parent.mkdir(parents=True)
    record = tmp_path / "codeteam2-call"
    stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > ' + shlex.quote(str(record)) +
                    '\nprintf "%s\\n" "${CODETEAM_SESSION+present}" >> ' + shlex.quote(str(record)) + '\n')
    stub.chmod(0o755)
    manifest = tmp_path / "example.toml"
    manifest.write_text(
        'product = "example"\nbase = "main"\norc_name = "Orc-Example"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "example"))}\n'
        'links = ["other", "Backporter"]\n'
        '[[assistants]]\nname = "Designer"\ntier = "design"\nlinks = ["other"]\n')
    team = runtime_codeteam.Team(manifest)
    team.team_file.parent.mkdir(parents=True)
    team.team_file.write_text('{"lanes": {}}')
    return team, record


@pytest.mark.parametrize("sender,location", [
    pytest.param("Orc-Example", "none", id="orchestrators-link"),
    pytest.param("Designer", "sibling", id="assistant-own-link-sibling"),
    pytest.param("Designer", "tool", id="assistant-own-link-tool-teams"),
])
def test_link_forwarding(runtime_codeteam, link_sandbox, tmp_path, sender, location):
    team, record = link_sandbox
    peer_manifest = tmp_path / ("tool/teams/other.toml" if location == "tool" else "peer.toml")
    if location != "none":
        peer_manifest.parent.mkdir(parents=True, exist_ok=True)
        peer_manifest.write_text(
            'product = "other"\nbase = "main"\n'
            f'repo = {json.dumps(str(tmp_path / "peer-repo"))}\n'
            f'worktree_root = {json.dumps(str(tmp_path / "peer"))}\n')
    args = SimpleNamespace(channel="link:other", sender=sender, type="note", to="someone",
                           text=["hello\nthere", "friend"])

    error = None
    try:
        runtime_codeteam.cmd_say(team, args)
    except SystemExit as exc:
        error = str(exc)
    assert error is None, error
    expected = (["say", str(team.manifest), "link:other", sender, "NOTE", "someone", "hello there friend", ""]
                if location == "none" else
                ["say", str(peer_manifest), "general", sender, "NOTE", "orc",
                 "[from team example] hello there friend", ""])
    assert record.read_text().splitlines() == expected
    assert not list((tmp_path / "peer").rglob("*.json"))
    channel = (team.link_channel("other") if location == "none"
               else team.assistant_link_channel(sender, "other"))
    lines = channel.read_text().splitlines() if channel.exists() else []
    if location == "none":
        assert lines == []
    else:
        assert len(lines) == 1
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} \| Designer \| NOTE someone \| hello there friend",
                            lines[0])


def test_link_missing_peer(runtime_codeteam, link_sandbox):
    team, record = link_sandbox
    args = SimpleNamespace(channel="link:other", sender="Designer", type="note", to="someone", text=["hello"])
    with pytest.raises(SystemExit, match="no manifest for team other"):
        runtime_codeteam.cmd_say(team, args)
    assert not record.exists()
    assert not team.assistant_link_channel("Designer", "other").exists()


def test_general_does_not_forward(runtime_codeteam, link_sandbox):
    team, record = link_sandbox
    args = SimpleNamespace(channel="general", sender="Orc-Example", type="note", to="all", text=["hello"])
    runtime_codeteam.cmd_say(team, args)
    assert not record.exists()
    lines = team.general.read_text().splitlines()
    assert len(lines) == 1 and "hello" in lines[0]

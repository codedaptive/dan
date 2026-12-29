# codechi:test zut
"""The loop reads its model turns path at each call."""
import json
from pathlib import Path

import pytest
from codeteam2.program import model_turns_path, open_team
from dan.manifest.codex_policy import CodexPolicy
from dan.program.session import open_session, runtime_ports


@pytest.mark.parametrize("name", ["first.json", "second.json"])
def test_model_turns_path(tmp_path, monkeypatch, name):
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "before.json"))
    assert model_turns_path() == tmp_path / "before.json"
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / name))
    assert model_turns_path() == tmp_path / name
    monkeypatch.delenv("CODETEAM_MODEL_TURNS")
    assert model_turns_path() == Path.home() / ".local/state/codeteam2/model-turns.json"


def test_open_team_reads_host_policy_again(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("CODETEAM_CLAUDE_BIN", str(tmp_path / "claude"))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        'product = "fixture"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "root"))}\n'
        'base = "main"\n[v2]\n'
    )
    session = open_session(runtime_ports(checkout=tmp_path), None)
    team = open_team(manifest, session=session)
    assert callable(getattr(team, "read_codex_policy", None))
    assert team.read_codex_policy() is None
    policy = tmp_path / ".codeteam" / "codex-launch-policy.toml"
    policy.parent.mkdir(exist_ok=True)
    policy.write_text(
        'model_provider = "proxy"\n'
        '[model_providers.proxy]\n'
        'name = "Proxy"\n'
        'base_url = "https://proxy.invalid/v1"\n'
        'wire_api = "responses"\n'
        'env_key = "PROXY_API_KEY"\n'
        '[model_providers.proxy.env_http_headers]\n'
        'X-Token = "PROXY_TOKEN"\n'
    )
    assert team.read_codex_policy() == CodexPolicy("proxy", {
        "name": "Proxy",
        "base_url": "https://proxy.invalid/v1",
        "wire_api": "responses",
        "env_key": "PROXY_API_KEY",
        "env_http_headers": {"X-Token": "PROXY_TOKEN"},
    })

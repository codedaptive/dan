# codechi:test zit
import json
import subprocess

import pytest

from v2.codeteam2.program import open_team


@pytest.mark.parametrize("repo_exists,remote,url,expected", [
    pytest.param(True, "mirror", "https://example.com/x.git", True, id="network-url"),
    pytest.param(True, "mirror", "/srv/repos/x.git", False, id="local-path-url"),
    pytest.param(True, "mirror", None, False, id="missing-remote"),
    pytest.param(False, "mirror", None, False, id="missing-repo-folder"),
    pytest.param(False, "git@example.com:x.git", None, False, id="colon-named-remote-missing-repo-folder"),
    pytest.param(True, "up/stream", "https://example.com/x.git", True, id="slash-named-remote"),
])
def test_open_team_checkpoint_url(tmp_path, monkeypatch, repo_exists, remote, url, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODETEAM_RC_OFF", raising=False)
    repo = tmp_path / "repo"
    if repo_exists:
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
    if url is not None:
        subprocess.run(["git", "-C", str(repo), "remote", "add", remote, url], check=True)
    path = tmp_path / "team.toml"
    path.write_text(
        'product = "fixture"\n'
        f'repo = {json.dumps(str(repo))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "base"))}\n'
        'repo_name = "fixture"\n'
        'base = "main"\n'
        f'heads_remote = {json.dumps(remote)}\n'
        '[v2]\n'
        'save_push = true\n'
        'mcp = false\n'
    )
    team = open_team(path)
    assert team.save_push is expected

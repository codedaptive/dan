# codechi:test zit
"""Integration behind base is put on base before a landing: fast-forwarded with no landing in flight."""
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.land_files import LANDING_FILE, POSITIONS_FILE
from dan.landing.landing.prepare import integration_onto_base
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.mark.parametrize(
    ("in_flight", "dirty"),
    [(False, False), (True, False), (False, True)],
    ids=["no-landing", "landing-in-flight", "no-landing-dirty-folder"],
)
def test_integration_onto_base_behind_base(tmp_path, monkeypatch, in_flight, dirty):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "app.txt").write_text("one\n")
    _git(repo, "add", "app.txt")
    _git(repo, "commit", "-q", "-m", "one")
    old = _git(repo, "rev-parse", "HEAD")
    _git(repo, "branch", "integration")
    (repo / "app.txt").write_text("two\n")
    _git(repo, "commit", "-q", "-am", "two")
    base = _git(repo, "rev-parse", "HEAD")
    folder = tmp_path / "jj-integration"
    _git(repo, "worktree", "add", "-q", str(folder), "integration")
    if dirty:
        (folder / "app.txt").write_text("mine\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    ports.history = SimpleNamespace(reset_integration=Mock(return_value="reset-position"))
    ports.emit = Mock()
    team.dir.mkdir(parents=True, exist_ok=True)
    positions = team.dir / POSITIONS_FILE
    positions.write_text(json.dumps({"refs": {"refs/heads/main": base, "refs/heads/integration": old}}))
    if in_flight:
        (team.dir / LANDING_FILE).write_text(json.dumps({"change_id": "A", "commit": base, "zone": "app"}))

    if dirty:
        with pytest.raises(SystemExit) as exc:
            integration_onto_base(ports, team, folder)
        assert exc.value.code == 1
        assert (folder / "app.txt").read_text() == "mine\n"
        assert _git(repo, "rev-parse", "refs/heads/integration") == old
        assert json.loads(positions.read_text())["refs"]["refs/heads/integration"] == old
        ports.history.reset_integration.assert_not_called()
        return

    integration_onto_base(ports, team, folder)

    recorded = json.loads(positions.read_text())["refs"]["refs/heads/integration"]
    if in_flight:
        ports.history.reset_integration.assert_called_once_with(folder, "integration", base)
        assert _git(repo, "rev-parse", "refs/heads/integration") == old
        assert recorded == "reset-position"
    else:
        ports.history.reset_integration.assert_not_called()
        assert _git(repo, "rev-parse", "refs/heads/integration") == base
        assert (folder / "app.txt").read_text() == "two\n"
        assert _git(folder, "status", "--porcelain") == ""
        assert recorded == base

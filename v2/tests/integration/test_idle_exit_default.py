import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codeteam2.team import Team
from conftest import integration_module

pytestmark = integration_module


def test_idle_exit_default_is_one_hour(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "scratch"\nrepo = "{tmp_path / "repo"}"\nbase = "main"\n'
                        f'worktree_root = "{tmp_path / "root"}"\n[v2]\n')
    assert Team(manifest).idle_exit_min == 60.0

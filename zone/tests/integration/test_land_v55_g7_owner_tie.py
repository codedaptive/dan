"""G7 attributes tied or whole-repo owners through frame files without an index."""
import importlib
import os
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("zones", [
    pytest.param({"data": ["."], "training": ["."]}, id="dot-zones"),
    pytest.param({"data": ["lab"], "training": ["lab"]}, id="specific-tie"),
])
def test_failing_members_attributes_tied_owners_by_frame(tmp_path, monkeypatch, zones):
    cl = setup.land_module(monkeypatch, tmp_path, "owner_tie_codeteam_land")
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    (repo / "lab").mkdir()
    (repo / "lab/a.py").write_text("VALUE = 0\n")
    (repo / "lab/b.py").write_text("def failure():\n    value = 0\n    return value\n")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "base")
    (repo / "lab/a.py").write_text("VALUE = 1\n")
    setup.git_out(repo, "commit", "-qam", "data squash")
    data = setup.git_out(repo, "rev-parse", "HEAD")
    (repo / "lab/b.py").write_text("def failure():\n    value = 0\n    return value + 1\n")
    setup.git_out(repo, "commit", "-qam", "training squash")
    training = setup.git_out(repo, "rev-parse", "HEAD")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\norchestrator = "Orc-Codeteam-jj"\n')
    team = cl.Team(manifest)
    team.zones = zones
    team.notify = Mock()
    rec = {"batch": [
        {"change_id": "A", "zone": "data", "commit": data, "changed": ["lab/a.py"]},
        {"change_id": "B", "zone": "training", "commit": training, "changed": ["lab/b.py"]},
    ]}
    assert not (repo / ".codegraph").exists()
    assert cl.failing_members(team, repo, rec, ["lab/b.py:3 failed"]) == (
        {"B": ["lab/b.py:3 failed"]}, [])
    team.notify.assert_not_called()

import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_zone_folder_paths_unit")


@pytest.mark.parametrize("at,own,tracked,disk,expected", [
    (None, ["src/*"], ["src/main.py"], ["src/main.py", "src/__pycache__/x.pyc"], ["src/main.py"]),
    ("request-sha", ["src/*"], ["src/main.py"], ["src/main.py", "src/__pycache__/x.pyc"], ["src/main.py"]),
    (None, ["src/main.py"], ["src/main.py"], ["app/jin.toml"], ["src/main.py"]),
    (None, ["src/main.py"], ["src/main.py", "app/jin.toml"], [], ["src/main.py", "app/jin.toml"]),
    (None, ["src/main.py"], ["src/main.py", "src/conftest.py"], [], ["src/main.py", "src/conftest.py"]),
], ids=["ccwuji-zone-tip-glob", "ccwuji-explicit-glob", "ccwuji-untracked-jin",
        "ccwuji-tracked-jin", "ccwuji-tracked-conftest"])
def test_zone_folder_paths(tmp_path, monkeypatch, at, own, tracked, disk, expected):
    for name in disk:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    team = SimpleNamespace(repo=tmp_path, zones={"app": own}, c=lambda key, default: default)
    def file_list(repo, rev, *, config):
        assert (repo, rev, config) == (tmp_path, at or "zone-sha", "cfg")
        return tracked
    monkeypatch.setattr(cl.codeteam_jj, "file_list", file_list)
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="zone-sha\n")), raising=False)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value="cfg"))
    monkeypatch.setattr(cl, "lane_deps", Mock(return_value=[]))
    monkeypatch.setattr(cl, "lane_rec", Mock(return_value={"path": "app"}))
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=True))

    assert cl.zone_folder_paths(team, "app", own, at=at) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

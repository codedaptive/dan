"""zone_folder_paths with a checks folder adds the covers of the checks its paths fall under, globs expanded and kept
only where the tree has them; without one it adds none."""
import importlib
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_zone_folder_paths_covers")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("checks,expected", [
    (True, ["tests/unit/x.py", "scripts/interface", "tests/unit", "zone/zone.mk"]),
    (False, ["tests/unit/x.py"]),
], ids=["covers-expanded-and-tracked", "no-checks-folder"])
def test_zone_folder_paths_checks_folder(tmp_path, monkeypatch, checks, expected):
    team = SimpleNamespace(repo=tmp_path, zones={"app": ["tests/unit/x.py"]}, c=lambda key, default: default)
    monkeypatch.setattr(cl.codeteam_jj, "file_list", Mock(return_value=[
        "scripts/interface/i.sh", "tests/unit/x.py", "zone/zone.mk"]))
    monkeypatch.setattr(cl, "lane_deps", Mock(return_value=[]))
    monkeypatch.setattr(cl, "lane_rec", Mock(return_value={"path": "app"}))
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=True))
    monkeypatch.setattr(cl, "cover_paths", Mock(return_value=[
        "scripts/interface", "tests/unit", "zone/zone*", "gone"]), raising=False)
    assert cl.zone_folder_paths(team, "app", ["tests/unit/x.py"], at="HEAD",
                                checks_folder=tmp_path if checks else None) == expected

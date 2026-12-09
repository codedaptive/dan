import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_covered_check_files_unit")


@pytest.mark.parametrize("zones,tips,files,expected", [
    (["app"], {"app": "a"}, {"a": ["lib/x.py", "other.py"]}, ["lib/x.py"]),
    (["app", "partner"], {"app": "a", "partner": "b"},
     {"a": ["lib/x.py", "lib/shared.py"], "b": ["lib/shared.py", "lib/y.py"]},
     ["lib/x.py", "lib/shared.py", "lib/y.py"]),
    (["app", "missing"], {"app": "a"}, {"a": ["lib/x.py"]}, ["lib/x.py"]),
], ids=["nested-file", "union-partner-tips", "missing-branch"])
def test_covered_check_files(monkeypatch, zones, tips, files, expected):
    team = SimpleNamespace(repo=Path("repo"))
    folder = Path("zone-folder")
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=True))
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="jj"))
    covers = Mock(return_value=["lib"])
    monkeypatch.setattr(cl, "zone_check_covers", covers)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value="cfg"))
    def git(repo, *args, **kwargs):
        zone = args[-1].removeprefix("refs/heads/zone/").removesuffix("^{commit}")
        return SimpleNamespace(returncode=0 if zone in tips else 1, stdout=tips.get(zone, ""))
    monkeypatch.setattr(cl, "git", git)
    monkeypatch.setattr(cl.codeteam_jj, "file_list", lambda repo, tip, config: files[tip])
    assert cl.covered_check_files(team, "app", folder, zones) == expected
    covers.assert_called_once_with(team, "app", folder, ["unit", "zone"])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

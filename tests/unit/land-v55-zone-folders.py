"""Standing worktrees and v5.5 zone folders in team order."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("with_zwt, expected", [
    pytest.param(True, ("standing/two/beta", "standing/one/alpha", "zwt/a", "zwt/b"), id="zone-folders"),
    pytest.param(False, ("standing/two/beta", "standing/one/alpha"), id="no-zone-folder"),
])
def test_zone_folders(tmp_path, with_zwt, expected):
    spec = importlib.util.spec_from_file_location(
        "zone_folders", Path(__file__).resolve().parents[2] / "bin/land_v55/zone_folders.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if with_zwt:
        (tmp_path / "zwt" / "b").mkdir(parents=True)
        (tmp_path / "zwt" / "a").mkdir()
        (tmp_path / "zwt" / "plain-file").touch()
    team = SimpleNamespace(root=tmp_path)
    codeteam = SimpleNamespace(lane_wt=lambda t, name, rec: t.root / "standing" / rec["folder"] / name,
                               land_v55=lambda t: True)
    lanes = {"beta": {"folder": "two"}, "alpha": {"folder": "one"}}
    assert module.zone_folders(codeteam, team, lanes) == [tmp_path / path for path in expected]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

"""lane_own_owns reads a ~ team.json path from the home folder (tests/unit/lane-own-owns.py, run as a script, holds the table)."""
import json

from lane_own_owns import lane_own_owns


def test_lane_own_owns_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "team.json").write_text(json.dumps({"lanes": {"AKit": {"owns": ["packages/New"]}}}))
    assert lane_own_owns("~/t/team.json", "AKit", ["fallback"]) == ("packages/New",)

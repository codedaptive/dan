"""Tests for team free-space rounding and collection across a shared volume."""
from unittest.mock import patch

import pytest

from codeteam2.deck import collect
from codeteam2.deck.collect._team_row import _free_gb
from conftest import integration_only
from deck_support import orc_team, orc_team_snapshot, write_manifest


@pytest.mark.parametrize("value,expected", [(123.456789, 123.46), (0.004, 0.0), (None, None)])
def test_free_gb(value, expected, tmp_path):
    with patch("codeteam2.deck.collect._team_row.disk_free_gib", return_value=value) as disk_free:
        assert _free_gb(tmp_path) == expected
    disk_free.assert_called_once_with(tmp_path)


@integration_only
def test_collect_shared_volume_free_gb(tmp_path):
    dirs, _, _ = orc_team(tmp_path)
    write_manifest(dirs["teams_dir"] / "bramble.toml", "bramble", tmp_path / "team-bramble", tmp_path / "repo-bramble")
    bramble_home = tmp_path / "team-bramble" / "team"
    bramble_home.mkdir(parents=True)
    (bramble_home / "team.json").write_text('{"product": "bramble", "lanes": {}}')

    with patch("codeteam2.deck.collect._team_row.disk_free_gib", return_value=87.654) as disk_free:
        snap = orc_team_snapshot(collect, dirs)

    assert {team["name"]: team["free_gb"] for team in snap["teams"]} == {"tessa": 87.65, "bramble": 87.65}
    assert snap["volume"]["free_gb"] == 87.65
    disk_free.assert_called_once()

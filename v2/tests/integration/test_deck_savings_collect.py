from conftest import deck_inputs
import json
import os
from datetime import datetime, timezone

import pytest

from dan.testing.deck import ReadOnlyHerdr
from deck_support import silent_lane_fixture, write_manifest
from dan.deck.collect import snapshot as collect

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

NOW = datetime(2026, 11, 20, 12, tzinfo=timezone.utc).timestamp()


def test_collect_reads_fixture_state_and_omits_savings_for_empty_state(tmp_path):
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt")
    state = tmp_path / "state"
    path = state / "tessera" / "savings.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text('{"session":"Coord-a","time":"2026-11-20T12:00:00Z","folder":"/elsewhere","verb":"query","output_tokens":10,"baseline_tokens":25}\n')
    herdr = ReadOnlyHerdr(agents=[], panes=[])
    folders["state_dir"] = state
    snap = collect.collect(deck_inputs(), now=NOW, herdr=herdr, ps_text="", cache=collect.Cache(), **folders)
    assert len(snap["savings"]) == 7
    assert snap["savings"][0] == {"day": datetime.fromtimestamp(NOW).date().isoformat(),
                                   "teams": [{"team": "other", "total": 15, "tools": {"ts": 15}}]}
    folders["state_dir"] = tmp_path / "empty-state"
    empty = collect.collect(deck_inputs(), now=NOW, herdr=herdr, ps_text="", cache=collect.Cache(), **folders)
    assert "savings" not in empty


def test_collect_default_reads_xdg_for_ccwuji_only(tmp_path, monkeypatch):
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt")
    del folders["state_dir"]
    home = tmp_path / "home"
    path = home / ".local" / "state" / "cctao" / "savings.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text('{"session":"Coord-a","time":"2026-11-20T12:00:00Z","folder":"/elsewhere","output_tokens":5,"baseline_tokens":12}\n')
    xdg = tmp_path / "xdg-state"
    xdg_cctao = xdg / "cctao" / "savings.jsonl"
    xdg_cctao.parent.mkdir(parents=True)
    xdg_cctao.write_text('{"session":"Coord-a","time":"2026-11-20T12:00:00Z","folder":"/elsewhere","output_tokens":1,"baseline_tokens":100}\n')
    xdg_path = xdg / "ccwuji" / "savings.jsonl"
    xdg_path.parent.mkdir(parents=True)
    xdg_path.write_text('{"session":"Coord-a","time":"2026-11-20T12:00:00Z","folder":"/elsewhere","output_tokens":3,"baseline_tokens":12}\n')
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_STATE_HOME", str(xdg))
    snap = collect.collect(deck_inputs(), now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="", cache=collect.Cache(), **folders)
    assert snap["savings"][0]["teams"] == [{"team": "other", "total": 16, "tools": {"cctao": 7, "ccwuji": 9}}]


def test_filtered_collect_places_savings_under_undisplayed_team(tmp_path):
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt")
    bramble = tmp_path / "team-bramble"
    write_manifest(folders["teams_dir"] / "bramble.toml", "bramble", bramble, tmp_path / "repo-bramble")
    state = tmp_path / "state"
    path = state / "tessera" / "savings.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text('{"session":"Coord-a","time":"2026-11-20T12:00:00Z","folder":'
                    + json.dumps(str(bramble / "work"))
                    + ',"output_tokens":5,"baseline_tokens":25}\n')
    folders["state_dir"] = state
    snap = collect.collect(deck_inputs(), names=["tessa"], now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="",
                           cache=collect.Cache(), **folders)
    assert [team["name"] for team in snap["teams"]] == ["tessa"]
    assert snap["savings"][0]["teams"] == [{"team": "bramble", "total": 20, "tools": {"ts": 20}}]

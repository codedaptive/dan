import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_deck import ReadOnlyHerdr, silent_lane_fixture
from codeteam2.deck import collect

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
    path.write_text('{"time":"2026-11-20T12:00:00Z","folder":"/elsewhere","verb":"query","output_tokens":10,"baseline_tokens":25}\n')
    herdr = ReadOnlyHerdr(agents=[], panes=[])
    folders["state_dir"] = state
    snap = collect.collect(now=NOW, herdr=herdr, ps_text="", cache=collect.Cache(), **folders)
    assert len(snap["savings"]) == 7
    assert snap["savings"][0] == {"day": datetime.fromtimestamp(NOW).date().isoformat(),
                                   "teams": [{"team": "other", "total": 15, "tools": {"ts": 15}}]}
    folders["state_dir"] = tmp_path / "empty-state"
    empty = collect.collect(now=NOW, herdr=herdr, ps_text="", cache=collect.Cache(), **folders)
    assert "savings" not in empty


def test_collect_default_uses_xdg_state_home(tmp_path, monkeypatch):
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt")
    del folders["state_dir"]
    state = tmp_path / "xdg-state"
    path = state / "mortar" / "savings.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text('{"time":"2026-11-20T12:00:00Z","folder":"/elsewhere","output_tokens":3,"baseline_tokens":12}\n')
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    snap = collect.collect(now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="", cache=collect.Cache(), **folders)
    assert snap["savings"][0]["teams"] == [{"team": "other", "total": 9, "tools": {"mr": 9}}]


def test_collect_empty_xdg_falls_back_to_home_state(tmp_path, monkeypatch):
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt")
    del folders["state_dir"]
    home = tmp_path / "home"
    path = home / ".local" / "state" / "temperare" / "savings.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text('{"time":"2026-11-20T12:00:00Z","folder":"/elsewhere","output_tokens":5,"baseline_tokens":12}\n')
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_STATE_HOME", "")
    snap = collect.collect(now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="", cache=collect.Cache(), **folders)
    assert snap["savings"][0]["teams"] == [{"team": "other", "total": 7, "tools": {"tm": 7}}]

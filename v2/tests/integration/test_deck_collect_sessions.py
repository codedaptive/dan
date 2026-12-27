# codechi:test zit
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.testing.deck import NOW
from deck_support import seat_state, seated, silent_lane_fixture, write_manifest
from loop_support import deck_inputs


@pytest.mark.parametrize("case,product,alpha_status,tessa_calls,alpha_calls,error", [
    ("shared", "tessa", "idle", 1, 0, None),
    ("separate", "alpha", "idle", 1, 1, None),
    ("other-session-address", "alpha", "absent", 1, 1, None),
    ("missing", "alpha", "?", 1, 0, "terminals dan-alpha: "),
    ("list-error", "alpha", "?", 1, 1, "terminals dan-alpha: "),
], ids=["shared", "separate", "other-session-address", "missing", "list-error"])
def test_collect_terminal_sessions(tmp_path, monkeypatch, case, product, alpha_status, tessa_calls, alpha_calls, error):
    from dan.deck.collect.snapshot import collect

    monkeypatch.setattr("loop_support.volume_reading", lambda path: 100.0)
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt")
    other = tmp_path / "other"
    silent_lane_fixture(other, other / "wt")
    write_manifest(folders["teams_dir"] / "alpha.toml", product, other / "team-tessa", other / "repo-tessa")
    ports, tessa, addresses = seated(deck_inputs(), {"a": "working", "b": "idle"})
    _, alpha, alpha_addresses = seated(deck_inputs(), {"dummy": "working", "a": "idle"})
    alpha.exit(alpha_addresses["dummy"], 0)
    seat_state(tmp_path / "team-tessa" / "team" / "v2" / "state.json", {"a": addresses["a"]})
    address = addresses["b"] if case == "shared" else alpha_addresses["a"]
    if case == "other-session-address":
        address = addresses["a"]
    seat_state(other / "team-tessa" / "team" / "v2" / "state.json", {"a": address})
    tessa.list = Mock(wraps=tessa.list)
    alpha.list = Mock(wraps=alpha.list, side_effect=RuntimeError("list unavailable") if case == "list-error" else None)
    sessions = []

    def open_terminals(session):
        sessions.append(session)
        return {"dan-tessa": tessa, "dan-alpha": None if case == "missing" else alpha}[session]

    ports = replace(ports, open_terminals=open_terminals)
    snap = collect(ports, now=NOW, ps_text="", **folders)
    statuses = {Path(team["manifest"]).stem: next(row["herdr"]["status"] for row in team["sessions"]
                                                 if row["key"] == "a") for team in snap["teams"]}
    assert statuses == {"tessa": "working", "alpha": alpha_status}
    assert set(sessions) == ({"dan-tessa"} if case == "shared" else {"dan-alpha", "dan-tessa"})
    assert (tessa.list.call_count, alpha.list.call_count) == (tessa_calls, alpha_calls)
    assert len(snap["errors"]) == (1 if error else 0)
    if error:
        assert snap["errors"][0].startswith(error)

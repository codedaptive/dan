# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.panes import FakePanes
from dan.model.team import Session
from dan.scheduler.runtime import Runtime


def _runtime(herdr=None):
    herdr = herdr or FakePanes(FakeClock())
    team = SimpleNamespace(
        product="dan-2x",
        data=SimpleNamespace(
            assistants={
                "Director-Dan2x": {"agent": "director"},
                "Designer-Dan2x": {"role": "designer"},
                "Nagatha": {"agent": "integration-builder"},
                "Kong": {"agent": "spec-guard", "role": "guard"},
            },
            manifest={"seats": {"lander": "Nagatha"}},
            root=Path("/team"),
        ),
        team_json=lambda: {},
        ports=SimpleNamespace(
            seats=SimpleNamespace(
                launch_target=lambda team_json, key: SimpleNamespace(
                    display={"orc": "Orc-Dan2x"}.get(key, key)
                )
            )
        ),
    )
    rt = Runtime.__new__(Runtime)
    rt.team = team
    rt.herdr = herdr
    return rt, herdr


def _session(key, kind, agent):
    return Session(key, key, kind, agent, Path("/team"))


def _tab_label(herdr, workspace, pane):
    pane_tab = next(row["tab_id"] for row in herdr.panes(workspace) if row["pane_id"] == pane)
    return next(row["label"] for row in herdr.tabs(workspace) if row["tab_id"] == pane_tab)


@pytest.mark.parametrize(
    "key,kind,agent,expected",
    [
        ("orc", "staff", "orc", "Orc-Dan2x"),
        ("Nagatha", "staff", "integration-builder", "Orc-Dan2x"),
        ("Director-Dan2x", "staff", "director", "direct"),
        ("loop", "lane", "loop-agent", "loop"),
    ],
    ids=["orc", "lander", "director", "lane"],
)
def test_ensure_pane(key, kind, agent, expected):
    rt, herdr = _runtime()
    ws = rt.workspace()
    pane = rt.ensure_pane(_session(key, kind, agent), ws)
    assert _tab_label(herdr, ws, pane) == expected


def test_ensure_pane_renames_legacy_orc_tab():
    rt, herdr = _runtime()
    created = herdr.workspace_create(str(rt.team.data.root), "dan-2x")
    ws = created["workspace"]["workspace_id"]
    herdr.tab_rename(created["tab"]["tab_id"], "orc")
    pane = rt.ensure_pane(_session("orc", "staff", "orc"), ws)
    labels = [tab["label"] for tab in herdr.tabs(ws)]
    assert _tab_label(herdr, ws, pane) == "Orc-Dan2x"
    assert "orc" not in labels
    assert labels.count("Orc-Dan2x") == 1


def test_workspace():
    rt, herdr = _runtime()
    ws = rt.workspace()
    assert herdr.tabs(ws)[0]["label"] == "Orc-Dan2x"

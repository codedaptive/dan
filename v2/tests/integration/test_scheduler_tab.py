# codechi:test zit
import pytest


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
def test_ensure_pane(key, kind, agent, expected, tab_runtime, tab_session, tab_label):
    rt, herdr = tab_runtime()
    ws = rt.workspace()
    pane = rt.ensure_pane(tab_session(key, kind, agent), ws)
    assert tab_label(herdr, ws, pane) == expected


def test_ensure_pane_renames_legacy_orc_tab(tab_runtime, tab_session, tab_label):
    rt, herdr = tab_runtime()
    created = herdr.workspace_create(str(rt.team.data.root), "dan-2x")
    ws = created["workspace"]["workspace_id"]
    herdr.tab_rename(created["tab"]["tab_id"], "orc")
    pane = rt.ensure_pane(tab_session("orc", "staff", "orc"), ws)
    labels = [tab["label"] for tab in herdr.tabs(ws)]
    assert tab_label(herdr, ws, pane) == "Orc-Dan2x"
    assert "orc" not in labels
    assert labels.count("Orc-Dan2x") == 1


def test_workspace(tab_runtime):
    rt, herdr = tab_runtime()
    ws = rt.workspace()
    assert herdr.tabs(ws)[0]["label"] == "Orc-Dan2x"

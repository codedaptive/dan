# codechi:test rit
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.deck.deck_terminal import deck_terminal
from dan.fakes.hc_core import FakeHcCore
from dan.fakes.terminals import FakeTerminals
from dan.team.constants import CODETEAM2, CT_HOME
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize("teams,no_motion,session,labels,running", [
    pytest.param(["alpha"], False, "dan-forge", {"dan.team": "forge", "dan.seat": "deck"}, set(), id="one-team"),
    pytest.param(["alpha"], True, "dan-forge", {"dan.team": "forge", "dan.seat": "deck"}, set(), id="one-team-no-motion"),
    pytest.param(["beta"], False, "dan-tessa", {"dan.team": "tessa", "dan.seat": "deck"}, set(), id="other-team"),
    pytest.param(["alpha", "beta"], False, "dan-deck", {"dan.seat": "deck"}, {"dan-deck"}, id="several-teams"),
    pytest.param([], False, "dan-deck", {"dan.seat": "deck"}, {"dan-deck"}, id="no-teams"),
])
def test_deck_terminal(tmp_path, teams, no_motion, session, labels, running):
    hc_core = FakeHcCore()
    hc_core.ensure = Mock(wraps=hc_core.ensure)
    started = []
    terminals = {}

    def open_terminals(name):
        if name not in terminals:
            terminals[name] = FakeTerminals(on_start=lambda *_: started.append(set(hc_core.running)))
        return terminals[name]

    products = {"alpha": "forge", "beta": "tessa"}
    ports = fake_deck(open_terminals=open_terminals, manifest=lambda path: SimpleNamespace(product=products[path.stem]))
    ports.files.ensure_folder(tmp_path)
    for name, product in products.items():
        ports.files.write_atomic(tmp_path / f"{name}.toml", f'product = "{product}"\n')
    output = []
    assert deck_terminal(ports, hc_core, output.append, teams, no_motion, teams_dir=tmp_path) == 0
    assert set(terminals) == {session}
    assert hc_core.running == running
    assert started == [running]
    if running:
        hc_core.ensure.assert_called_with("dan-deck")
    else:
        hc_core.ensure.assert_not_called()
    terminal, = terminals[session].list()
    assert terminal.name == "deck"
    assert terminal.cwd == str(CT_HOME)
    assert terminal.argv == tuple([str(CODETEAM2), "deck", *teams, *(["--no-motion"] if no_motion else [])])
    assert terminal.labels == labels
    assert deck_terminal(ports, hc_core, output.append, teams, no_motion, teams_dir=tmp_path) == 0
    assert output == ["deck already running"]
    assert set(terminals) == {session}
    assert terminals[session].list() == [terminal]
    assert started == [running]
    if not running:
        hc_core.ensure.assert_not_called()


def test_deck_terminal_restarts_after_exit(tmp_path):
    hc_core = FakeHcCore()
    terminals = FakeTerminals()
    old = terminals.run("deck", str(CT_HOME), [str(CODETEAM2), "deck", "alpha"],
                        {"dan.team": "forge", "dan.seat": "deck"})
    terminals.exit(old.address, 0)
    terminals.run = Mock(wraps=terminals.run)
    open_terminals = Mock(return_value=terminals)
    ports = fake_deck(open_terminals=open_terminals, manifest=lambda path: SimpleNamespace(product="forge"))
    ports.files.ensure_folder(tmp_path)
    ports.files.write_atomic(tmp_path / "alpha.toml", 'product = "forge"\n')
    output = []

    assert deck_terminal(ports, hc_core, output.append, ["alpha"], teams_dir=tmp_path) == 0
    open_terminals.assert_called_once_with("dan-forge")
    terminals.run.assert_called_once_with("deck", str(CT_HOME), [str(CODETEAM2), "deck", "alpha"],
                                          {"dan.team": "forge", "dan.seat": "deck"})
    terminal, = terminals.list()
    assert terminal.address != old.address
    assert terminal.state == "live"
    assert terminal.name == "deck"
    assert terminal.argv == (str(CODETEAM2), "deck", "alpha")
    assert terminal.labels == {"dan.team": "forge", "dan.seat": "deck"}
    assert output == []


@pytest.mark.program
@pytest.mark.parametrize("args", [["--json"], ["--web"], ["--web", "alpha", "--port", "9000", "--no-motion"]])
def test_deck_command(monkeypatch, capsys, args):
    from codeteam2 import deck_app, deck_serve

    monkeypatch.delenv("NO_MOTION", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(deck_app, "deck_ports", fake_deck)
    serve = Mock(return_value=17)
    monkeypatch.setattr(deck_serve, "serve", serve)
    if "--json" in args:
        assert deck_app.main(args) == 0
        snapshot = json.loads(capsys.readouterr().out)
        assert snapshot["teams"] == [] and snapshot["at"] == loop.clock.now()
        serve.assert_not_called()
    else:
        assert deck_app.main(args) == 17
        custom = "--port" in args
        serve.assert_called_once_with(["alpha"] if custom else [], port=9000 if custom else 8770,
                                      interval=2.0, thresholds=None, motion_on=not custom)

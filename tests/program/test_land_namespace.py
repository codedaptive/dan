"""A program owns its state and wires every verb in the public parser."""
from argparse import _SubParsersAction
from dataclasses import fields
from inspect import signature

import pytest
from dan.landing.main.cli import parser
from dan.program.landing import open_landing
from entry_team import ROOT


@pytest.mark.program
def test_land_namespace(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/isolated-agent")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    first, second = (open_landing(ROOT / "bin") for _ in range(2))
    for name in ("team", "merged_bases", "stage_sequence", "reservation_said", "jin", "receipts"):
        assert getattr(first, name) is not getattr(second, name)
    for entry in (first, second):
        assert not [f.name for f in fields(entry) if not hasattr(entry, f.name)]
        team, commands = entry.dispatch()
        assert team is entry.team
        verbs, = [a for a in parser(entry)._actions if isinstance(a, _SubParsersAction)]
        assert commands.keys() == verbs.choices.keys()
        for command in commands.values():
            signature(command).bind(team, object())
        assert entry.docs_queue().docs_next(tmp_path) is None

# codechi:test zit
"""A program owns its state and wires every verb in the public parser."""
import importlib
import importlib.util
import sys
from argparse import _SubParsersAction
from contextlib import nullcontext
from dataclasses import fields
from inspect import signature
from types import ModuleType, SimpleNamespace

import pytest
from dan.landing.checks import proof
from dan.landing.main.cli import parser
from dan.program import landing
from dan.program.landing import open_landing
from entry_team import ROOT


@pytest.mark.parametrize("refusal", ["none", "inner", "outer"])
def test_jin_operation(monkeypatch, tmp_path, refusal):
    created = []
    observed = []

    class TingSync:
        def __init__(self, proc, *, operation_id):
            self.proc = proc
            self.operation_id = operation_id

    class Ccjin:
        def __init__(self, proc, binary, *, slot, sync):
            self.proc = proc
            self.binary = binary
            self.options = {"slot": slot, "sync": sync}
            created.append(self)

        def prove(self, root, *, level, base=None, env=None):
            observed.append((self, root, level, base))
            return {"exit": 0, "tests": [], "findings": [], "refusal": None}

    name = "dan.adapters.ting_sync"
    if importlib.util.find_spec(name) is None:
        module = ModuleType(name)
        module.TingSync = TingSync
        monkeypatch.setitem(sys.modules, name, module)
    else:
        module = importlib.import_module(name)
        monkeypatch.setattr(module, "TingSync", TingSync)
    monkeypatch.setattr(landing, "Ccjin", Ccjin)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    monkeypatch.delenv("CODETEAM_CCTING", raising=False)
    monkeypatch.delenv("CODETEAM_CCJIN", raising=False)
    ports = landing.open_landing(tmp_path / "bin")
    assert created == []
    assert "jin" not in vars(ports)
    previous = ports.jin
    assert created == [previous]
    assert previous.binary == str(tmp_path / "bin" / "ccjin")
    assert previous.options.get("slot") is True
    assert "before_slot" not in previous.options

    with pytest.raises(RuntimeError, match="refused") if refusal == "outer" else nullcontext():
        with ports.jin_operation("outer"):
            outer = ports.jin
            assert outer.binary == str(tmp_path / "bin" / "ccjin")
            assert outer.options.get("slot") is True
            assert "before_slot" not in outer.options
            assert outer.options["sync"].operation_id == "outer"
            assert outer.options["sync"].proc is ports.proc
            assert ports.jin is outer
            team = SimpleNamespace(m={"land": {"jin": 2}, "env": {"TMPDIR": str(tmp_path)}},
                                   root=tmp_path, manifest=tmp_path / "team.toml")
            rec = {"tree": str(tmp_path / "request"), "wo": "request"}
            identities = []
            for tip in ("zone-tip-a", "zone-tip-b"):
                proof.request_gate(ports, team, rec, tip)
                scoped, root, level, base = observed[-1]
                assert scoped is not outer and scoped is not previous
                identities.append(scoped.options["sync"].operation_id)
                assert (root, level, base) == (tmp_path / "request", "zut", tip)
                assert rec["result_ids"] == []
                assert ports.jin is outer
            assert all(identity and identity != "outer" for identity in identities)
            assert identities[0] != identities[1]
            with pytest.raises(RuntimeError, match="refused") if refusal == "inner" else nullcontext():
                with ports.jin_operation("inner"):
                    assert ports.jin.options["sync"].operation_id == "inner"
                    if refusal == "inner":
                        raise RuntimeError("refused")
            assert ports.jin is outer
            if refusal == "outer":
                raise RuntimeError("refused")

    assert ports.jin is previous
    with ports.jin_operation("next"):
        assert ports.jin.options["sync"].operation_id == "next"
        assert ports.jin is not outer
    assert ports.jin is previous


@pytest.mark.program
def test_land_namespace(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/isolated-agent")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    first, second = (open_landing(ROOT / "bin") for _ in range(2))
    for name in ("team", "merged_bases", "stage_sequence", "reservation_said", "jin"):
        assert getattr(first, name) is not getattr(second, name)
    for entry in (first, second):
        assert not [f.name for f in fields(entry) if not hasattr(entry, f.name)]
        team, commands = entry.dispatch()
        assert team is entry.team
        verbs, = [a for a in parser()._actions if isinstance(a, _SubParsersAction)]
        assert commands.keys() == verbs.choices.keys()
        for command in commands.values():
            signature(command).bind(team, object())
        assert entry.docs_queue().docs_next(tmp_path) is None


@pytest.mark.program
@pytest.mark.parametrize("verb", ["queue", "findings"])
def test_read_only_opens_no_process_services(verb, monkeypatch, tmp_path):
    from dan.landing.main.cli import main
    from dan.testing.program_tools import calls, tool_environment

    tools = tool_environment(tmp_path)
    monkeypatch.setenv("PATH", tools["PATH"])
    # Landing puts the user's Cargo bin ahead of the system directories.
    (tmp_path / ".cargo").mkdir()
    (tmp_path / ".cargo/bin").symlink_to(tools["PATH"])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SSH_AUTH_SOCK", "herdr.sock.unavailable")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{tmp_path}"\nworktree_root = "{tmp_path}"\n')
    ports = open_landing(ROOT / "bin")
    main(lambda: ports, [str(manifest), verb])
    assert not {"proc", "launchd", "history", "jin"}.intersection(vars(ports))
    assert calls(tmp_path, "launchctl") == []

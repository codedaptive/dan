# codechi:test zut
from dataclasses import MISSING, fields

import pytest

from dan.ports.cli import CommandPorts
from dan.ports.deck import DeckPorts
from dan.ports.git import HistoryGit
from dan.ports.plugin import PluginPorts
from dan.ports.session import CheckPorts, RuntimePorts


@pytest.mark.parametrize(
    "cls,env_field",
    [
        (CommandPorts, "env"),
        (CheckPorts, "env"),
        (RuntimePorts, "env"),
        (DeckPorts, "environ"),
        (PluginPorts, "environ"),
    ],
    ids=["CommandPorts", "CheckPorts", "RuntimePorts", "DeckPorts", "PluginPorts"],
)
def test_ports_repr_and_str_hide_environment(cls, env_field):
    kwargs = {
        f.name: None
        for f in fields(cls)
        if f.init and f.default is MISSING and f.default_factory is MISSING
    }
    kwargs[env_field] = {"SECRET_TOKEN": "synthetic-value-1"}
    obj = cls(**kwargs)
    if cls is RuntimePorts:
        for f in fields(cls):
            if not f.init:
                setattr(obj, f.name, None)
    assert "synthetic-value-1" not in repr(obj)
    assert "synthetic-value-1" not in str(obj)
    assert "SECRET_TOKEN" not in repr(obj)


def test_runtime_ports_has_no_workspace_field():
    assert "workspace" not in {f.name for f in fields(RuntimePorts)}


def test_runtime_ports_late_bound_fields():
    late_bound = {f.name: f for f in fields(RuntimePorts) if not f.init}
    assert set(late_bound) == {"proc", "history", "zit_try_lock", "git"}
    assert late_bound["git"].type is HistoryGit
    assert late_bound["git"].repr is False
    assert late_bound["git"].compare is False

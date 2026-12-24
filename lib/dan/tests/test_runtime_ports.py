# codechi:test zut
from collections.abc import Callable
from dataclasses import MISSING, fields

import pytest

from dan.ports.session import RuntimePorts


@pytest.mark.parametrize("name, field_type, default", [
    ("agent_name", Callable, MISSING),
    ("agent_name_legacy", Callable | None, None),
])
def test_runtime_ports_label_fields(name, field_type, default):
    declared = {f.name: f for f in fields(RuntimePorts)}
    assert name in declared
    f = declared[name]
    assert (f.type, f.init, f.kw_only, f.default, f.default_factory) == (field_type, True, True, default, MISSING)


@pytest.mark.parametrize("explicit", [False, True], ids=["omitted", "explicit"])
def test_runtime_ports_legacy_name(explicit):
    required = {
        f.name: object() for f in fields(RuntimePorts)
        if f.init and f.default is MISSING and f.default_factory is MISSING and f.name != "agent_name_legacy"
    }
    legacy = object()
    if explicit:
        required["agent_name_legacy"] = legacy
    ports = RuntimePorts(**required)
    assert ports.agent_name_legacy is (legacy if explicit else required["agent_name"])

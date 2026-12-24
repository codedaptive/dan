# codechi:test zut
from collections.abc import Callable
from dataclasses import MISSING, fields

import pytest

from dan.ports.session import RuntimePorts


@pytest.mark.parametrize("name, field_type, default", [
    ("agent_name", Callable, MISSING),
    ("agent_name_legacy", Callable, MISSING),
])
def test_runtime_ports_label_fields(name, field_type, default):
    declared = {f.name: f for f in fields(RuntimePorts)}
    assert name in declared
    f = declared[name]
    assert (f.type, f.init, f.kw_only, f.default, f.default_factory) == (field_type, True, True, default, MISSING)

# codechi:test zit
from types import SimpleNamespace

import pytest
from dan.landing.recheck.findings import compile_step_owner
from dan.landing.recheck import findings as recheck_findings
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports


@pytest.mark.parametrize("name,record,expected", [
    pytest.param("compile a (src/a)", {"wo": "w", "zone": "landed"},
                 ({"wo": "w"}, {"wo": "w", "zone": "b"}), id="compile-zone-folder"),
    pytest.param("compile batch (src/a)", {"wo": "w", "zone": "landed"},
                 ({"wo": "w"}, {"wo": "w", "zone": "orc"}), id="compile-batch-cause"),
    pytest.param("tests a (src/a)", {"wo": "w", "zone": "landed"},
                 ({"wo": "w"}, {"wo": "w", "zone": "landed"}), id="non-compile-step"),
    pytest.param("compile a (src/a)", None, ({"wo": "w"}, None), id="none-record"),
])
def test_compile_step_owner(name, record, expected):
    team = SimpleNamespace(zones={"a": ["src/x"], "b": ["src/a"]})
    owner = lambda test: ({"wo": "w"}, record)
    ports = queue_ports()
    ports.fix_forward_owner = lambda t, folder: next((zone for zone, dirs in t.zones.items() if folder in dirs))
    assert compile_step_owner(team, owner, ports=ports)({'name': name}) == expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, recheck_findings, 'fix_forward_owner')

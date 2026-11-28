import importlib
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_compile_step_owner")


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
    assert cl.compile_step_owner(team, owner)({"name": name}) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

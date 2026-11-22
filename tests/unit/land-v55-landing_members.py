"""Waiting record member normalization."""

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_batch_members", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("record, expected", [
    pytest.param({"change_id": "A", "zone": "app"}, [{"change_id": "A", "zone": "app"}], id="single"),
    pytest.param({"batch": [{"change_id": "A"}, {"change_id": "B"}]}, [{"change_id": "A"}, {"change_id": "B"}], id="batch-order"),
])
def test_landing_members(record, expected):
    assert cl.landing_members(record) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

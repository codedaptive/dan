import importlib
import sys
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_orc_jin_checks")


@pytest.mark.parametrize("manifest,expected", [
    ({"orchestrator_jin_checks": {"zone": ["tests-integration", "root-zone"]}},
     ["run", "tests-integration", "root-zone"]),
    ({}, ["run"]),
], ids=["orc-zone-ids", "no-orc-ids"])
def test_ccjin_run_args_orc(manifest, expected):
    team = SimpleNamespace(m=manifest)
    assert cl.ccjin_run_args(team, "orc", "zone") == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

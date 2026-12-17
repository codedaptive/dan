# codechi:test zut
"""Each patrol entry imports from a cold module cache without starting a program or loading an adapter."""
import importlib
import sys
from unittest.mock import patch

import pytest


@pytest.mark.parametrize("module", ["dan.patrol", "dan.patrol.lane_lines", "dan.patrol.lead_state",
                                    "dan.patrol.findings"])
def test_fresh_interpreter_import(module):
    with patch.dict(sys.modules):
        for name in list(sys.modules):
            if name.partition(".")[0] in {"dan", "codeteam2", "codeteam_v1"}:
                del sys.modules[name]
        assert importlib.import_module(module).__name__ == module
        assert not any(name.startswith(("codeteam2", "codeteam_v1", "dan.adapters")) for name in sys.modules)

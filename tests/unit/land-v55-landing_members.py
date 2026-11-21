"""Waiting record member normalization."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_batch_members", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize("record, expected", [
    pytest.param({"change_id": "A", "zone": "app"}, [{"change_id": "A", "zone": "app"}], id="single"),
    pytest.param({"batch": [{"change_id": "A"}, {"change_id": "B"}]}, [{"change_id": "A"}, {"change_id": "B"}], id="batch-order"),
])
def test_landing_members(record, expected):
    assert cl.landing_members(record) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

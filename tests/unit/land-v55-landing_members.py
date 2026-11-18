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


def test_single_record_is_one_member():
    rec = {"change_id": "A", "zone": "app"}
    assert cl.landing_members(rec) == [{"change_id": "A", "zone": "app"}]


def test_batch_members_preserve_approval_order():
    rec = {"batch": [{"change_id": "A"}, {"change_id": "B"}]}
    assert cl.landing_members(rec) == [{"change_id": "A"}, {"change_id": "B"}]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

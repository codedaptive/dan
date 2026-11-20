"""Contract for the reland commit message."""
import importlib.machinery
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_reland_message_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_reland_message_names_work_order_without_commit_id():
    message = cl.reland_message("v2-reland-app-1")
    assert message == "v2-reland-app-1: bring back the work taken off exchange before the v5 move\n"
    assert not re.search(r"[0-9a-f]{7,}", message)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

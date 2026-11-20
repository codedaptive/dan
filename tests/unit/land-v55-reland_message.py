"""Contract for the reland commit message."""
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("reland_message_unit", ROOT / "bin" / "land_v55" / "reland_message.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_reland_message_names_work_order_without_commit_id():
    message = module.reland_message("v2-reland-app-1")
    assert message == "v2-reland-app-1: bring back the work taken off exchange before the v5 move\n"
    assert not re.search(r"[0-9a-f]{7,}", message)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

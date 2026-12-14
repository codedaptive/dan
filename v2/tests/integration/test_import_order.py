import os
from pathlib import Path
import subprocess
import sys

import pytest

from conftest import integration_module

pytestmark = integration_module


@pytest.mark.parametrize("module", ["codeteam2.patrol", "codeteam2.lane_lines", "codeteam2.lead_state"])
def test_fresh_interpreter_import(module):
    v2 = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        cwd=v2,
        env={**os.environ, "PYTHONPATH": os.pathsep.join((str(v2), str(v2.parent / "lib")))},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr

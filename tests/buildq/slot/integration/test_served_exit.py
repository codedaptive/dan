# codechi:test zit
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("code,expected", [pytest.param(-15, -15, id="sigterm")])
def test_served_exit_like_tool(code, expected):
    root = Path(__file__).resolve().parents[4]
    script = "\n".join([
        "import sys",
        "from pathlib import Path",
        "root = Path(sys.argv[1])",
        "sys.path[:0] = [str(root / 'bin'), str(root / 'lib')]",
        "from buildq.slot.wiring import LocalSlot, exit_like_tool",
        "from dan.buildq.slot.served import Served",
        "exit_like_tool(LocalSlot(root), Served(int(sys.argv[2])).code)",
    ])
    result = subprocess.run([sys.executable, "-c", script, str(root), str(code)], check=False)
    assert result.returncode == expected

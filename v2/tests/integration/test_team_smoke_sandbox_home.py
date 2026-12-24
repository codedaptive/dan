# codechi:test zit
import os
from pathlib import Path
import subprocess
import sys


def test_smoke_sandbox_uses_home_state_root(tmp_path):
    root = Path(__file__).resolve().parents[3]
    env = os.environ.copy()
    env["HOME"] = str(tmp_path)
    env["PYTHONPATH"] = str(root / "lib")
    output = subprocess.check_output(
        [sys.executable, "-c", "from smoke_run.constants import SANDBOX; print(str(SANDBOX))"],
        cwd=root / "v2" / "smoke",
        env=env,
        text=True,
    )
    assert output.strip() == str(tmp_path / ".local" / "state" / "codeteam" / "sandbox")

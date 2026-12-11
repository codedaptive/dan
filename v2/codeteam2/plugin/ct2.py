import subprocess
import sys
from pathlib import Path

from .constants import CODETEAM2


def ct2(*args: str | Path, capture: bool = False) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(CODETEAM2), *map(str, args)]
    if capture:
        return subprocess.run(cmd, capture_output=True, text=True)
    return subprocess.run(cmd)

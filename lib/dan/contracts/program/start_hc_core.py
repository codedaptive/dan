import subprocess
import time
from pathlib import Path


def start_hc_core(binary: str, env: dict[str, str], path: Path) -> None:
    subprocess.run([binary, "server", "start"], env=env, check=True, capture_output=True, timeout=30)
    for _ in range(200):
        if path.exists():
            break
        time.sleep(0.05)
    assert path.exists(), f"hc socket not created: {path}"

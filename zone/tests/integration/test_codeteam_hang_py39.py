"""Exercise the hang watch and its loaded siblings under macOS Python 3.9."""

import os
from pathlib import Path
import subprocess

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_codeteam_hang_runs_on_python39():
    python = Path("/usr/bin/python3")
    if not python.exists():
        pytest.skip("/usr/bin/python3 is absent")
    version = subprocess.run(
        [str(python), "-I", "-c", "import sys; print(*sys.version_info[:2])"],
        capture_output=True, text=True, check=True,
    )
    if version.stdout.strip() != "3 9":
        pytest.skip("/usr/bin/python3 is not Python 3.9")

    script = """
import os
import sys
sys.path.insert(0, sys.argv[1])
import codeteam_hang as hang
assert hang.parse_cputime('1:02.50') == 62.5
assert hang.settings({'CODETEAM_HANG_WINDOW': '30', 'CODETEAM_HANG_CPU_PCT': '2'}) == (30.0, 2.0)
hang._rusage_cpu(os.getpid())
hang._process_table()
hang.tree_cpu(os.getpid())
watch = hang.HangWatch(30.0, 2.0, 0.0)
watch.output(1.0)
watch.sample(2.0, {os.getpid(): 0.5})
watch.hung(2.0)
"""
    result = subprocess.run(
        [str(python), "-I", "-c", script, str(Path(__file__).resolve().parents[3] / "share")],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr

"""orc_package_refusal finds lane_walls in its parent share; a ZIT because a child python imports copied files."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)

HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"


def test_import_finds_lane_walls_in_parent_share(tmp_path):
    hooks = tmp_path / "share/claude-hooks"
    hooks.mkdir(parents=True)
    for name in ("orc_package_refusal.py", "code_package_folder.py"):
        shutil.copyfile(HOOKS / name, hooks / name)
    (tmp_path / "share/lane_walls.py").write_text(
        'ORCHESTRATOR = "orc"\nMARK = "temp-share-walls"\nclass Walls: pass\n'
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c",
         "import sys; sys.path.insert(0, sys.argv[1]); "
         "import orc_package_refusal; print(orc_package_refusal.lane_walls.MARK)",
         str(hooks)],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "temp-share-walls"

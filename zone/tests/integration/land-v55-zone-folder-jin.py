"""Narrow folder paths carry the lane's jin.toml only for ccjin teams and only when present."""
import importlib
import os
import sys
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-g4-ccjin-setup")
sandbox = setup.sandbox
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark
cl = setup.sets_setup.helpers.cl


@pytest.mark.parametrize("ccjin,present", [(True, True), (True, False), (False, True)],
                         ids=["ccjin", "ccjin-missing", "no-ccjin"])
def test_zone_folder_paths_lane_jin(sandbox, ccjin, present):
    box = sandbox
    setup.configure(box, "receipts", ccjin=ccjin)
    if present:
        (box.repo / "app/jin.toml").write_text("# lane checks\n")
        box.git("add", "app/jin.toml")
        box.git("commit", "-qm", "seed lane checks")
    box.git("branch", "-f", "integration", "main")
    box.cut("setup")
    with patch.dict(os.environ, box.env, clear=True):
        paths = cl.zone_folder_paths(cl.Team(box.manifest), "app", own=["app/a.txt"])
    assert ("app/jin.toml" in paths) is (ccjin and present)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

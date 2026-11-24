"""The stale-target sweep with free space unknown, on a real temporary tree."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import time
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

tree_module = ModuleType("codeteam_order_trees")
tree_module.order_trees = Mock()
with patch.dict(sys.modules, {"codeteam_order_trees": tree_module}):
    from codeteam_stale_target import sweep_stale_targets


class StaleTargetsDiskTests(unittest.TestCase):
    NOW = 1704067200
    OLD = NOW - 7200

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.root = base / "team space"
        self.tree = self.root / "wo" / "lane" / "ticket"
        self.target = self.tree / "target"
        deps = self.target / "debug" / "deps"
        deps.mkdir(parents=True)
        (deps / "artifact").write_text("old")
        (self.tree / "cargo-target").mkdir()
        for path in (deps / "artifact", deps, self.target / "debug", self.target):
            os.utime(path, (self.OLD, self.OLD))
        self.manifest = base / "demo.toml"
        self.manifest.write_text(f'worktree_root = "{self.root}"\n[env]\nCODETEAM_CARGO_TARGET = "1"\n')
        self.queue = base / "queue"
        self.queue.mkdir()
        self.popen = Mock()
        tree_module.order_trees.return_value = {self.tree}
        tz = patch.dict(os.environ, {"TZ": "UTC"})
        tz.start()
        time.tzset()
        self.addCleanup(time.tzset)
        self.addCleanup(tz.stop)

    def test_stale_target_is_removed_when_free_space_is_unknown(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = sweep_stale_targets([self.manifest], self.queue, Mock(return_value=set()),
                                         Mock(return_value=None), None, now=self.NOW, popen=self.popen)
        self.assertEqual(result, [f"removed {self.tree}/target (beside cargo-target; no build queued or running)"])
        self.assertEqual(output.getvalue(), f"2024-01-01 00:00:00 disk (free unknown): removed {self.tree}/target "
                                            "(beside cargo-target; no build queued or running)\n")
        self.assertFalse(self.target.exists())
        self.assertEqual((self.root / ".trash" / "20240101-000000-ticket-target" / "debug" / "deps" /
                          "artifact").read_text(), "old")
        self.popen.assert_called_once()

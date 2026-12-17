# codechi:test zut
"""The stale-target sweep with free space unknown, with simulated worktrees."""
from datetime import datetime
import contextlib
import io
import pytest
import unittest

from unittest.mock import Mock

from dan.buildq.targets import sweep_stale_targets


class StaleTargetsDiskTests(unittest.TestCase):
    NOW = datetime(2024, 1, 1).timestamp()
    OLD = NOW - 7200

    @pytest.fixture(autouse=True)
    def setup_files(self, tmp_path, cleanup_ports):
        self.ports = cleanup_ports
        self.fs = self.ports.files
        self.base = tmp_path
        base = self.base
        self.root = base / "team space"
        self.tree = self.root / "wo" / "lane" / "ticket"
        self.target = self.tree / "target"
        deps = self.target / "debug" / "deps"
        self.fs.ensure_folder(deps)
        self.fs.write(deps / "artifact", "old")
        self.fs.ensure_folder(self.tree / "cargo-target")
        self.fs.ensure_folder(self.tree / ".git")
        for path in (deps / "artifact", deps, self.target / "debug", self.target):
            self.fs.set_times(path, (self.OLD, self.OLD))
        self.manifest = base / "demo.toml"
        self.fs.write(self.manifest, f'worktree_root = "{self.root}"\n[env]\nCODETEAM_CARGO_TARGET = "1"\n')
        self.queue = base / "queue"
        self.fs.ensure_folder(self.queue)

    def test_stale_target_is_removed_when_free_space_is_unknown(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = sweep_stale_targets([self.manifest], self.queue, Mock(return_value=set()),
                                         Mock(return_value=None), None, now=self.NOW, ports=self.ports)
        self.assertEqual(result, [f"removed {self.tree}/target (beside cargo-target; no build queued or running)"])
        self.assertEqual(output.getvalue(), f"2024-01-01 00:00:00 disk (free unknown): removed {self.tree}/target "
                                            "(beside cargo-target; no build queued or running)\n")
        self.assertFalse(self.fs.exists(self.target))
        self.assertEqual(self.fs.read_text(self.root / ".trash" / "20240101-000000-ticket-target" / "debug" / "deps" /
                          "artifact"), "old")
        self.assertEqual(len(self.ports.cleanups()), 1)

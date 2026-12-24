# codechi:test zut
"""Unit tests for stale target cleanup."""

from datetime import datetime
import contextlib
import io
from pathlib import Path
import pytest
import unittest

from unittest.mock import Mock

from dan.buildq.targets import sweep_stale_targets


class StaleTargetsTests(unittest.TestCase):
    NOW = datetime(2024, 1, 1).timestamp()
    OLD = NOW - 7200

    @pytest.fixture(autouse=True)
    def setup_files(self, tmp_path, cleanup_ports, monkeypatch):
        self.ports = cleanup_ports
        self.fs = self.ports.files
        self.base = tmp_path
        self.root = self.base / "team space"
        self.fs.ensure_folder(self.root)
        self.tree = self.root / "wo" / "lane" / "ticket"
        self.target = self.tree / "target"
        self.fs.ensure_folder(self.target / "debug" / "deps")
        self.fs.write(self.target / "debug" / "deps" / "artifact", "old")
        self.cargo = self.tree / "cargo-target"
        self.fs.ensure_folder(self.cargo)
        self.fs.write(self.cargo / "keep", "cargo output")
        for path in (self.target / "debug" / "deps" / "artifact", self.target / "debug" / "deps",
                     self.target / "debug", self.target):
            self.fs.set_times(path, (self.OLD, self.OLD))
        self.fs.write(self.tree / "fresh-file", "active tree")
        self.fs.set_times(self.tree, (self.NOW - 60, self.NOW - 60))
        self.manifest = self.base / "demo.toml"
        self.fs.write(self.manifest, f'worktree_root = "{self.root}"\n[env]\nCODETEAM_CARGO_TARGET = "1"\n')
        self.queue = self.base / "queue"
        self.fs.ensure_folder(self.queue)
        self.queued = Mock(return_value=set())
        self.runs = Mock(return_value=None)
        self.discover = Mock(return_value={self.tree})
        monkeypatch.setattr("dan.buildq.targets.order_trees", self.discover)
        self.output = io.StringIO()

    def sweep(self, manifests=None, have_gb=200.0):
        with contextlib.redirect_stdout(self.output):
            return sweep_stale_targets([self.manifest] if manifests is None else manifests, self.queue,
                                       self.queued, self.runs, have_gb, now=self.NOW, ports=self.ports)

    def test_stale_target_is_removed_despite_fresh_tree_and_cargo_output_stays(self):
        result = self.sweep()
        self.assertEqual(result, [f"removed {self.tree}/target (beside cargo-target; no build queued or running)"])
        self.assertEqual(self.output.getvalue(), f"2024-01-01 00:00:00 disk (200 GB free): removed {self.tree}/target "
                                                  "(beside cargo-target; no build queued or running)\n")
        self.assertFalse(self.fs.exists(self.target))
        self.assertTrue(self.fs.is_dir(self.tree))
        self.assertEqual(self.fs.read_text(self.cargo / "keep"), "cargo output")
        self.assertEqual(self.fs.read_text(self.root / ".trash" / "20240101-000000-ticket-target" / "debug" / "deps" /
                          "artifact"), "old")

    def test_missing_queue_folder_removes_nothing_and_reads_no_manifest(self):
        self.queue = self.base / "no-queue"
        self.assertEqual(self.sweep(), [])
        self.assertTrue(self.fs.info(self.target / "debug" / "deps" / "artifact").is_file)
        self.assertFalse(self.fs.exists(self.root / ".trash"))
        self.discover.assert_not_called()
        self.runs.assert_not_called()
        self.assertEqual(self.ports.cleanups(), [])

    def test_home_queue_folder_is_read_from_home(self):
        self.queue = Path("~/queue")
        result = self.sweep()
        self.assertEqual(result, [f"removed {self.tree}/target (beside cargo-target; no build queued or running)"])

    def test_queued_tree_is_kept(self):
        self.queued.return_value = {self.fs.realpath(self.tree)}
        self.assertEqual(self.sweep(), [])
        self.assertTrue(self.fs.is_dir(self.target))
        self.assertEqual(self.ports.cleanups(), [])

    def test_other_checkout_queue_keeps_tree(self):
        checkout = self.base / "other-checkout"
        other_queue = checkout / "run" / "queue"
        self.runs.return_value = (checkout, checkout / "teams" / "demo.toml")
        self.queued.side_effect = lambda q: {self.fs.realpath(self.tree)} if q == other_queue else set()
        self.assertEqual(self.sweep(), [])
        self.queued.assert_any_call(other_queue)
        self.runs.assert_called_with("demo")
        self.assertTrue(self.fs.is_dir(self.target))
        self.assertEqual(self.ports.cleanups(), [])

    def test_recent_write_in_the_target_or_two_levels_down_keeps_it(self):
        for path in (self.target, self.target / "debug" / "deps"):
            with self.subTest(path=path):
                self.fs.set_times(path, (self.NOW - 60, self.NOW - 60))
                self.assertEqual(self.sweep(), [])
                self.assertTrue(self.fs.is_dir(self.target))
                self.fs.set_times(path, (self.OLD, self.OLD))

    def test_target_without_cargo_target_is_kept(self):
        self.fs.remove((self.cargo / "keep"))
        self.fs.remove_tree(self.cargo)
        self.assertEqual(self.sweep(), [])
        self.assertTrue(self.fs.is_dir(self.target))
        self.assertEqual(self.ports.cleanups(), [])

    def test_symlink_target_is_kept(self):
        original = self.tree / "actual-target"
        self.fs.move_atomic(self.target, original)
        self.fs.symlink(self.target, original)
        self.assertEqual(self.sweep(), [])
        self.assertTrue(self.fs.is_link(self.target))
        self.assertTrue(self.fs.is_dir(original))
        self.assertEqual(self.ports.cleanups(), [])

    def test_manifests_without_opt_in_are_left_alone(self):
        for env in ("", '[env]\nCODETEAM_CARGO_TARGET = "0"\n', '[env]\nCCDAN_CARGO_TARGET = "1"\n'):
            with self.subTest(env=env):
                self.fs.write(self.manifest, f'worktree_root = "{self.root}"\n{env}')
                self.discover.reset_mock()
                self.queued.reset_mock()
                self.runs.reset_mock()
                self.assertEqual(self.sweep(), [])
                self.assertTrue(self.fs.is_dir(self.target))
                self.discover.assert_not_called()
                self.runs.assert_not_called()
                self.assertEqual(self.ports.cleanups(), [])

    def test_one_background_removal_per_root_with_quoted_trash_path(self):
        second = self.root / "wo" / "lane" / "second"
        self.fs.ensure_folder(second / "target")
        self.fs.ensure_folder(second / "cargo-target")
        self.fs.set_times(second / "target", (self.OLD, self.OLD))
        self.discover.return_value = {self.tree, second}
        result = self.sweep()
        self.assertCountEqual(result, [
            f"removed {self.tree}/target (beside cargo-target; no build queued or running)",
            f"removed {second}/target (beside cargo-target; no build queued or running)",
        ])
        self.assertEqual(self.ports.cleanups(), [["sh", "-c", f"rm -rf '{self.root}/.trash'/*"]])
        self.assertTrue(self.fs.is_dir(second / "cargo-target"))

    def test_each_root_that_loses_a_target_gets_one_background_removal(self):
        other = self.base / "other space"
        other_tree = other / "wo" / "lane" / "other"
        self.fs.ensure_folder(other_tree / "target")
        self.fs.ensure_folder(other_tree / "cargo-target")
        self.fs.set_times(other_tree / "target", (self.OLD, self.OLD))
        second_manifest = self.base / "other.toml"
        self.fs.write(second_manifest, f'worktree_root = "{other}"\n[env]\nCODETEAM_CARGO_TARGET = "1"\n')
        self.discover.side_effect = lambda root, *, files: {self.tree} if root == self.root else {other_tree}
        self.assertEqual(len(self.sweep([self.manifest, second_manifest])), 2)
        self.assertCountEqual(self.ports.cleanups(), [
            ["sh", "-c", f"rm -rf '{self.root}/.trash'/*"],
            ["sh", "-c", f"rm -rf '{other}/.trash'/*"],
        ])

"""Record readers tolerate races and writers never expose partial JSON."""
import builtins
import importlib.machinery
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_v55_record_race", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class _PartialFile:
    """An open file whose write puts half the text on disk, flushed, then raises OSError."""

    def __init__(self, file):
        self.file = file

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.file.close()

    def write(self, text):
        self.file.write(text[:len(text) // 2])
        self.file.flush()
        raise OSError("injected partial write")


class FakeTeam:
    wo_file = cl.Team.wo_file
    wo = cl.Team.wo
    save_wo = cl.Team.save_wo

    def __init__(self, root):
        self.dir = root
        self.root = root
        self.repo = root / "repo"
        (root / "wo").mkdir()


class RecordRaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.team = FakeTeam(Path(self.temp.name))
        self.live = self.team.wo_file("ticket")
        self.retired = self.live.with_suffix(".retired.json")
        self.old = '{"wo": "ticket", "zone": "app", "tree": "record-race-no-such-tree"}\n'
        self.live.write_text(self.old)

    def _remove_after_bad_record(self, bad_text, vanish=False):
        bad = self.team.wo_file("aaa")
        bad.write_text(bad_text)
        joined = {"wo": "zzz", "zone": "app", "workspace": "workspace-z", "joined": "yes"}
        self.team.wo_file("zzz").write_text(json.dumps(joined))
        original = Path.read_text

        def read(path, *args, **kwargs):
            if vanish and path == bad:
                path.unlink()
            return original(path, *args, **kwargs)

        remove = Mock()
        retire = Mock()
        cfg = self.team.dir / "config"
        with patch.object(Path, "read_text", read), patch.object(cl, "uncommitted", return_value=False), \
             patch.object(cl.codeteam_jj, "remove_folder", remove), patch.object(cl, "retire_request", retire):
            try:
                cl.remove_joined(self.team, "app", cfg)
            except (FileNotFoundError, json.JSONDecodeError) as exc:
                self.fail(f"bad record stopped later joined record: {exc}")
        remove.assert_called_once_with(self.team.repo, "workspace-z", config=cfg)
        retire.assert_called_once_with(self.team, joined, "zit")

    def test_vanished_record_is_skipped_and_later_record_removed(self):
        self._remove_after_bad_record('{"wo": "aaa"}', vanish=True)

    def test_torn_record_is_skipped_and_later_record_removed(self):
        self._remove_after_bad_record('{"wo": "x", "zo')

    def test_permission_error_propagates(self):
        with patch.object(Path, "read_text", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                cl.remove_joined(self.team, "app", self.team.dir / "config")

    def _write(self, kind):
        if kind == "save":
            self.team.save_wo({"wo": "ticket", "zone": "app"})
        elif kind == "request":
            cl.retire_request(self.team, {"wo": "ticket", "workspace": "ws"}, "zit")
        else:
            with patch.object(cl, "entry_path", return_value=None), \
                 patch.object(cl, "git", return_value=SimpleNamespace(stdout="", returncode=0)):
                cl.cmd_wo_retire(self.team, SimpleNamespace(wo="ticket", force=False, reason="done"))

    def _failed_write(self, kind):
        # save_record calls open() from codeteam-land's namespace; the file opens for real and its first write
        # lands half the text on disk before failing, so save_record faces a real partial temporary file, which it
        # must remove, leaving the target and the wo/*.json glob unchanged.
        def partial_open(path, mode="r", *args, **kwargs):
            return _PartialFile(builtins.open(path, mode, *args, **kwargs))

        with patch.object(cl, "now", return_value="fixed-time"), \
             patch.object(cl, "open", partial_open, create=True):
            with self.assertRaisesRegex(OSError, "injected partial write"):
                self._write(kind)

    def _assert_glob_json(self):
        for path in (self.team.dir / "wo").glob("*.json"):
            try:
                json.loads(path.read_text())
            except json.JSONDecodeError as exc:
                self.fail(f"reader glob exposed partial JSON at {path.name}: {exc}")

    def test_save_wo_preserves_json_bytes(self):
        self._write("save")
        self.assertEqual(self.live.read_text(), '{\n "wo": "ticket",\n "zone": "app"\n}\n')

    def _partial_write_rows(self, kind, rows):
        for row in rows:
            with self.subTest(row=row):
                root = Path(self.temp.name) / row
                root.mkdir()
                self.team = FakeTeam(root)
                self.live = self.team.wo_file("ticket")
                self.retired = self.live.with_suffix(".retired.json")
                self.live.write_text(self.old)
                self._failed_write(kind)
                if row == "live-bytes":
                    self.assertEqual(self.live.read_text(), self.old)
                elif row == "glob-parseable":
                    self._assert_glob_json()
                else:
                    self.assertFalse(self.retired.exists())

    def test_save_wo_partial_write_preserves_existing_target(self):
        self._partial_write_rows("save", ("live-bytes", "glob-parseable"))

    def test_retire_request_preserves_json_bytes(self):
        with patch.object(cl, "now", return_value="fixed-time"):
            self._write("request")
        self.assertEqual(self.retired.read_text(), '{\n "wo": "ticket",\n "workspace": "ws",\n'
                         ' "retired": "fixed-time",\n "removed_by": "zit"\n}\n')

    def test_retire_request_partial_write_leaves_no_partial_target(self):
        self._partial_write_rows("request", ("retired-absent", "glob-parseable", "live-bytes"))

    def test_cmd_wo_retire_preserves_json_bytes(self):
        with patch.object(cl, "now", return_value="fixed-time"):
            self._write("command")
        self.assertEqual(self.retired.read_text(), '{\n "wo": "ticket",\n'
                         ' "zone": "app",\n "tree": "record-race-no-such-tree",\n "retired": "fixed-time",\n'
                         ' "retired_reason": "done"\n}\n')

    def test_cmd_wo_retire_partial_write_leaves_no_partial_target(self):
        self._partial_write_rows("command", ("retired-absent", "glob-parseable", "live-bytes"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

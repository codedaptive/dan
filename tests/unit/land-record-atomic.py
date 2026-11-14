#!/opt/homebrew/bin/python3 -u
"""A work order's record is never seen half-written (Orc-Mortar #4234 via Orc-Codeteam-jj #4236, D440): save_wo and
wo-retire's .retired.json write a temporary file and move it into place (save_record), so a reader of wo/*.json
running beside them, or a write cut short by a full disk, finds the whole old record or the whole new one. The failing
write is simulated: Path.write_text writes half its text, then raises ENOSPC."""
import importlib.machinery
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
        loader.exec_module(module)
    return module


cl = load("cl_record_atomic", ROOT / "bin" / "codeteam-land")
REAL_WRITE_TEXT = Path.write_text


class FakeTeam:
    """Only the record methods of codeteam-land's Team, on a scratch folder."""
    wo_file = cl.Team.wo_file
    wo = cl.Team.wo
    save_wo = cl.Team.save_wo

    def __init__(self, d: Path):
        self.dir = self.repo = self.root = d
        (d / "wo").mkdir()


def half_then_full_disk(self, data, *args, **kwargs):
    REAL_WRITE_TEXT(self, data[: len(data) // 2])
    raise OSError(28, "No space left on device")


def scratch():
    return Path(tempfile.mkdtemp(prefix="land-record-atomic-"))


def test_a_save_cut_short_leaves_the_old_record_whole():
    d = scratch()
    try:
        team = FakeTeam(d)
        team.save_wo({"wo": "a", "zone": "cli", "tree": "/t/a"})
        with patch.object(Path, "write_text", half_then_full_disk):
            try:
                team.save_wo({"wo": "a", "zone": "cli", "tree": "/t/a", "joined": "now"})
            except OSError:
                pass
        assert json.loads(team.wo_file("a").read_text()) == {"wo": "a", "zone": "cli", "tree": "/t/a"}
    finally:
        shutil.rmtree(d)


def test_a_save_leaves_only_the_record():
    d = scratch()
    try:
        team = FakeTeam(d)
        team.save_wo({"wo": "a", "zone": "cli"})
        team.save_wo({"wo": "a", "zone": "cli", "joined": "now"})
        assert sorted(p.name for p in (d / "wo").iterdir()) == ["a.json"]
        assert team.wo("a") == {"wo": "a", "zone": "cli", "joined": "now"}
    finally:
        shutil.rmtree(d)


def test_a_retire_cut_short_leaves_no_torn_retired_record():
    d = scratch()
    try:
        team = FakeTeam(d)
        team.save_wo({"wo": "a", "zone": "cli", "tree": str(d / "gone"), "branch": "wo/cli/a"})
        a = SimpleNamespace(wo="a", force=False, reason=None)
        with patch.object(cl, "entry_path", return_value=None), \
                patch.object(cl, "git", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)), \
                patch.object(Path, "write_text", half_then_full_disk):
            try:
                cl.cmd_wo_retire(team, a)
            except OSError:
                pass
        assert not team.wo_file("a").with_suffix(".retired.json").exists()
        assert team.wo("a")["zone"] == "cli"
    finally:
        shutil.rmtree(d)


def test_a_retire_keeps_the_whole_record_as_retired():
    d = scratch()
    try:
        team = FakeTeam(d)
        team.save_wo({"wo": "a", "zone": "cli", "tree": str(d / "gone"), "branch": "wo/cli/a"})
        a = SimpleNamespace(wo="a", force=False, reason="done")
        with patch.object(cl, "entry_path", return_value=None), \
                patch.object(cl, "git", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
            cl.cmd_wo_retire(team, a)
        assert sorted(p.name for p in (d / "wo").iterdir()) == ["a.retired.json"]
        kept = json.loads((d / "wo" / "a.retired.json").read_text())
        assert kept["zone"] == "cli" and kept["retired_reason"] == "done" and kept["retired"]
    finally:
        shutil.rmtree(d)


if __name__ == "__main__":
    for fn in (test_a_save_cut_short_leaves_the_old_record_whole, test_a_save_leaves_only_the_record,
               test_a_retire_cut_short_leaves_no_torn_retired_record, test_a_retire_keeps_the_whole_record_as_retired):
        fn()
    print("all passed")

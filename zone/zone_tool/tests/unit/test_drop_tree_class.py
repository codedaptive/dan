import contextlib
import importlib.machinery
import importlib.util
import json
import subprocess
from types import SimpleNamespace

import pytest

from zone_tool.parse_submit import parse_submit


@pytest.fixture
def tree_class_pre(tmp_path, monkeypatch):
    """A worktree whose git folder names the class pre; returns the fake subprocess.run git answers with it."""
    (tmp_path / "gitdir").mkdir()
    (tmp_path / "gitdir" / "codeteam-class").write_text("pre\n")
    for name in ("CLASS", "CODETEAM_WARMING", "CODETEAM_SESSION", "CODETEAM_JOBS_PER_SLOT", "CODETEAM_LANDING",
                 "CODETEAM_TEST_GROUP", "CODETEAM_SLOT_CLASS"):
        monkeypatch.delenv(name, raising=False)

    def fake_run(args, **kwargs):
        answer = {"--git-dir": tmp_path / "gitdir", "--show-toplevel": tmp_path}
        found = [str(path) for flag, path in answer.items() if args[:2] == ["git", "rev-parse"] and flag in args]
        return SimpleNamespace(returncode=0 if found else 1, stdout=f"{found[0]}\n" if found else "")

    return lambda: monkeypatch.setattr(subprocess, "run", fake_run)


@pytest.mark.parametrize("job_class", ["dev", "full"])
def test_submit_ignores_tree_class(tree_class_pre, job_class):
    tree_class_pre()
    assert parse_submit(["--class", job_class, "--", "true"])["class"] == job_class


def _load_slot(root):
    loader = importlib.machinery.SourceFileLoader("codeteam_slot", str(root / "bin" / "codeteam-slot"))
    slot = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(slot)
    return slot


def test_slot_job_dev_ignores_tree_class(tree_class_pre, root, tmp_path, monkeypatch):
    slot = _load_slot(root)
    tree_class_pre()
    monkeypatch.setattr(slot, "queue_lock", lambda q: contextlib.nullcontext())
    assert json.loads(slot.write_job(tmp_path / "queue", "cargo", ["check"]).read_text())["class"] == "dev"

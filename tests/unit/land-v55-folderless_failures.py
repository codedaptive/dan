"""folderless_failures keeps a folderless zone's failure value and drops everything else."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_folderless_failures_test", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_failed_value_is_kept():
    assert cl.folderless_failures(["gone"], set(), {"gone": "failed: boom"}) == {"gone": "failed: boom"}


def test_failed_after_publish_is_kept():
    assert cl.folderless_failures(["gone"], set(), {"gone": "failed-after-publish"}) == {"gone": "failed-after-publish"}


def test_put_off_value_is_dropped():
    assert cl.folderless_failures(["gone"], set(), {"gone": "later"}) == {}


def test_zone_with_folder_is_dropped():
    assert cl.folderless_failures(["here"], {"here"}, {"here": "failed: boom"}) == {}


def test_zone_not_in_zones_is_dropped():
    assert cl.folderless_failures(["gone"], set(), {"gone": "failed: boom", "other": "failed: x"}) == {"gone": "failed: boom"}


def test_snapshot_excludes_folder_that_exists_on_disk(tmp_path, monkeypatch):
    (tmp_path / "zwt/here").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    assert cl.folderless_failures(["here"], set(), {"here": "failed: boom"}) == {"here": "failed: boom"}


def test_non_string_previous_value_is_dropped():
    assert cl.folderless_failures(["gone"], {"other"}, {"gone": 3}) == {}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

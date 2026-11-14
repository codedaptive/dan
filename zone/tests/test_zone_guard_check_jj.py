import importlib.util
import json
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[2] / "share" / "claude-hooks" / "zone-guard.py"


@pytest.fixture
def guard_and_folders(tmp_path, monkeypatch):
    team = tmp_path / "team"
    folder = team / "wo" / "zone" / "request-one"
    (folder / ".jj").mkdir(parents=True)
    record = team / "land" / "wo" / "request-one.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"tree": str(folder), "workspace": "request-one", "bookmark": "zone/zone"}))
    monkeypatch.setenv("CODETEAM_SWT", str(team / "workcrews" / "zone" / "swt"))
    monkeypatch.setenv("CODETEAM_SESSION", "zone")
    monkeypatch.setenv("CODETEAM_ZONE", "zone")
    monkeypatch.syspath_prepend(str(HOOK.parent))
    spec = importlib.util.spec_from_file_location("zone_guard_check_jj", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, team, folder


def test_bare_absorb_in_request_is_denied_with_jj_route(guard_and_folders):
    guard, _, folder = guard_and_folders
    with pytest.raises(guard.Denied) as denied:
        guard.check_jj(["absorb"], str(folder))
    assert str(denied.value).startswith(guard.JJ_ROUTE)
    assert "jj absorb --into 'zone/zone..@'" in str(denied.value)


def test_exact_into_in_request_passes(guard_and_folders):
    guard, _, folder = guard_and_folders
    assert guard.check_jj(["absorb", "--into", "zone/zone..@"], str(folder)) is None


def test_absorb_in_git_only_request_passes(guard_and_folders):
    guard, _, folder = guard_and_folders
    (folder / ".jj").rmdir()
    (folder / ".git").mkdir()
    assert guard.check_jj(["absorb"], str(folder)) is None


def test_absorb_in_zone_folder_passes(guard_and_folders):
    guard, team, _ = guard_and_folders
    folder = team / "zwt" / "zone"
    (folder / ".jj").mkdir(parents=True)
    assert guard.check_jj(["absorb"], str(folder)) is None


def test_status_in_request_passes(guard_and_folders):
    guard, _, folder = guard_and_folders
    assert guard.check_jj(["status"], str(folder)) is None

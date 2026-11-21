"""_last_activity over a real workspace: files with fixed mtimes and a .jj folder in a temp folder, so these are
integration tests; git is faked. The fixture `activity_workspace` and `status_git` are
test_v55_walkers.py's, loaded here by path."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path

loader = importlib.machinery.SourceFileLoader("v55_walkers", str(Path(__file__).resolve().parent.parent / "test_v55_walkers.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
walkers = importlib.util.module_from_spec(spec)
loader.exec_module(walkers)
activity_workspace = walkers.activity_workspace
status_git = walkers.status_git


def test_last_activity_jj_on_filters_deletions_before_cap(runtime_codeteam, monkeypatch, activity_workspace):
    (activity_workspace / ".jj").mkdir()
    status = "".join(f" D a/f{i:03}.txt\n" for i in range(600)) + " M z/edited.txt\n"
    status_git(runtime_codeteam, monkeypatch, status)
    assert runtime_codeteam._last_activity(activity_workspace) == 2000000000.0


def test_last_activity_jj_off_caps_all_status_lines(runtime_codeteam, monkeypatch, activity_workspace):
    status = "".join(f" D a/f{i:03}.txt\n" for i in range(600)) + " M z/edited.txt\n"
    status_git(runtime_codeteam, monkeypatch, status)
    assert runtime_codeteam._last_activity(activity_workspace) == 1000000000.0


def test_last_activity_jj_on_keeps_d_in_filename(runtime_codeteam, monkeypatch, activity_workspace):
    (activity_workspace / ".jj").mkdir()
    edited = activity_workspace / "z" / "Dfile.txt"
    edited.write_text("edited\n")
    os.utime(edited, (2100000000, 2100000000))
    status_git(runtime_codeteam, monkeypatch, " M z/Dfile.txt\n")
    assert runtime_codeteam._last_activity(activity_workspace) == 2100000000.0

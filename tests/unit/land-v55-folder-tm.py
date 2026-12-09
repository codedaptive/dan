"""Time Machine exclusions at v5.5 folder creation."""
import fcntl
import importlib
import sys
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_folder_tm")
folders = setup.tm_folders(cl)


@pytest.mark.parametrize("exists", [False, True], ids=["created-excludes-once", "existing-no-exclusion"])
def test_zone_folder_exclusion(folders, tmp_path, monkeypatch, exists):
    folder = tmp_path / "zwt" / "app"
    if exists:
        monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock())
        folder.mkdir(parents=True)
    assert cl.ensure_zone_folder(folders.team, "app", folders.cfg) == (folder, "zone/app")
    assert folders.time_machine.build_dirs.call_args_list == ([] if exists else [call(folder)])
    assert folders.time_machine.exclude.call_args_list == ([] if exists else [call([folder / "DerivedData"])])


def test_zone_exclusion_runs_after_lock_release(folders):

    def check_lock(paths):
        with open(folders.team.repo / ".git" / cl.codeteam_jj.LOCK_NAME, "a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    folders.time_machine.exclude.side_effect = check_lock
    cl.ensure_zone_folder(folders.team, "app", folders.cfg)
    assert folders.time_machine.exclude.call_count == 1


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

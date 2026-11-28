"""Unit contracts for Time Machine exclusions at v5.5 integration and request folder creation."""
import importlib
import sys
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_folder_tm_unit")
folders = setup.tm_folders(cl)


@pytest.mark.parametrize("exists", [False, True], ids=["created-excludes-once", "existing-no-exclusion"])
def test_integration_folder_exclusion(folders, tmp_path, exists):
    folder = tmp_path / "jj-integration"
    if exists:
        folder.mkdir()
    assert cl.integration_folder(folders.team, folders.cfg) == folder
    assert folders.time_machine.build_dirs.call_args_list == ([] if exists else [call(folder)])
    assert folders.time_machine.exclude.call_args_list == ([] if exists else [call([folder / "DerivedData"])])


@pytest.mark.parametrize("fails", [False, True], ids=["created-excludes-once", "failed-add-no-exclusion"])
def test_request_folder_exclusion(folders, tmp_path, monkeypatch, fails):
    folder = tmp_path / "wo" / "app" / "ticket"
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(tmp_path / "zwt" / "app", "zone/app")))
    if fails:
        monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", Mock(side_effect=cl.codeteam_jj.JjError("add failed")))
        with pytest.raises(cl.codeteam_jj.JjError, match="add failed"):
            cl.wo_cut_folder(folders.team, "app", "ticket", ["app"])
    else:
        assert cl.wo_cut_folder(folders.team, "app", "ticket", ["app"]) == folder
    assert folders.time_machine.build_dirs.call_args_list == ([] if fails else [call(folder)])
    assert folders.time_machine.exclude.call_args_list == ([] if fails else [call([folder / "DerivedData"])])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

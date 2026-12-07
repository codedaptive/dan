import importlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_request_folder_target_unit")


@pytest.mark.parametrize("zone_folder,partners,expected", [
    ("zone-folder", ["partner", "other"], ["app/a.py", "work.py", "generated.py", "lib/x.py"]),
    (None, [], ["app/a.py", "work.py", "generated.py"]),
], ids=["partners-covered-last", "no-zone-folder"])
def test_request_folder_target(monkeypatch, zone_folder, partners, expected):
    team = SimpleNamespace(zones={"app": ["app"]})
    rec = {"zone": "app", "workspace": "rwt-w", "paths": ["app"], "partners": partners}
    if zone_folder is not None:
        rec["zone_folder"] = zone_folder
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app/a.py"]))
    monkeypatch.setattr(cl, "working_copy_matches", Mock(return_value=["work.py"]))
    monkeypatch.setattr(cl, "generated_targets", Mock(return_value=["generated.py"]))
    covered = Mock(return_value=["lib/x.py"])
    monkeypatch.setattr(cl, "covered_check_files", covered)
    assert cl.request_folder_target(team, rec) == expected
    if zone_folder is not None:
        covered.assert_called_once_with(team, "app", Path(zone_folder), ["app", "partner", "other"])
    else:
        covered.assert_not_called()

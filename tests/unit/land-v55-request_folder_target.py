import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_request_folder_target_unit")


@pytest.mark.parametrize("history,zone_folder,partners,expected,at", [
    ("jj", "zone-folder", ["partner", "other"],
     ["app", "app/a.py", "gone", ".", "lib/", "work.py", "generated.py", "lib/x.py"], "rwt-w@"),
    ("jj", None, [], ["app", "app/a.py", "gone", ".", "lib/", "work.py", "generated.py"], "rwt-w@"),
    ("ccwuji", None, [], ["app", "app/a.py", ".", "lib/", "work.py", "generated.py"], "request-sha"),
], ids=["partners-covered-last", "no-zone-folder", "ccwuji-request-head"])
def test_request_folder_target(monkeypatch, history, zone_folder, partners, expected, at):
    team = SimpleNamespace(repo="repo", zones={"app": ["app"]})
    rec = {"zone": "app", "workspace": "rwt-w", "tree": "request-tree", "paths": ["app"], "partners": partners}
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value=history))
    monkeypatch.setattr(cl, "git", Mock(side_effect=lambda repo, *args, **kwargs: {
        (rec["tree"], "rev-parse", "HEAD"): SimpleNamespace(returncode=0, stdout="request-sha\n")
    }[(repo, *args)]), raising=False)
    if zone_folder is not None:
        rec["zone_folder"] = zone_folder
    file_list = Mock(return_value=["app/a.py", "lib/b.py"])
    monkeypatch.setattr(cl.codeteam_jj, "file_list", file_list)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value="cfg"))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app", "app/a.py", "gone", ".", "lib/"]))
    monkeypatch.setattr(cl, "working_copy_matches", Mock(return_value=["work.py"]))
    monkeypatch.setattr(cl, "generated_targets", Mock(return_value=["generated.py"]))
    covered = Mock(return_value=["lib/x.py"])
    monkeypatch.setattr(cl, "covered_check_files", covered)
    assert cl.request_folder_target(team, rec) == expected
    cl.zone_folder_paths.assert_called_once_with(team, "app", ["app"], at=at)
    if history == "ccwuji":
        file_list.assert_called_once_with("repo", "request-sha", config="cfg")
    else:
        file_list.assert_not_called()
    if zone_folder is not None:
        covered.assert_called_once_with(team, "app", Path(zone_folder), ["app", "partner", "other"])
    else:
        covered.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

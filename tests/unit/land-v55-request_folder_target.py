import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_request_folder_target_unit")


def test_request_folder_target(monkeypatch):
    team = SimpleNamespace(repo="repo", zones={"app": ["app"]})
    rec = {"zone": "app", "workspace": "rwt-w", "tree": "request-tree", "paths": ["app"], "zone_folder": "zone-folder"}
    monkeypatch.setattr(cl, "git", Mock(side_effect=lambda repo, *args, **kwargs: {
        (rec["tree"], "rev-parse", "HEAD"): SimpleNamespace(returncode=0, stdout="request-sha\n")
    }[(repo, *args)]), raising=False)
    file_list = Mock(return_value=["app/a.py", "lib/b.py"])
    monkeypatch.setattr(cl.codeteam_jj, "file_list", file_list)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value="cfg"))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app", "app/a.py", "gone", ".", "lib/"]))
    monkeypatch.setattr(cl, "generated_targets", Mock(return_value=["generated.py"]))
    assert cl.request_folder_target(team, rec) == ["app", "app/a.py", ".", "lib/", "generated.py"]
    cl.zone_folder_paths.assert_called_once_with(team, "app", ["app"], at="request-sha")
    file_list.assert_called_once_with("repo", "request-sha", config="cfg")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

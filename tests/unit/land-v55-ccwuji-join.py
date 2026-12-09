"""Join's carry of ccjin receipts."""
import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_join_unit")


@pytest.mark.parametrize("root_files,status,paths", [
    ([], "", None),
    (["jin.toml"], " M validation/jin/modified.json\n?? validation/jin/new.json\n"
     " D validation/jin/deleted.json\n",
     ["validation/jin/modified.json", "validation/jin/new.json", "validation/jin/deleted.json"]),
    (["jin.toml"], " M validation/jin/modified.json\n M app/file\n", []),
    (["jin.toml"], " M app/file\n", []),
], ids=["no-ccjin", "receipt-changes", "receipts-and-other-work", "no-receipt-changes"])
def test_carry_receipts_ccwuji(tmp_path, monkeypatch, root_files, status, paths):
    team = SimpleNamespace(c=lambda key, default: root_files)
    git = Mock(return_value=SimpleNamespace(stdout=status))
    save = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "_git", git)
    monkeypatch.setattr(cl.codeteam_jj, "save_paths", save)
    cl.carry_receipts(team, {"tree": str(tmp_path)})
    if paths is None:
        git.assert_not_called()
    else:
        git.assert_called_once_with(["status", "--porcelain", "-uall", "--no-renames"], tmp_path)
    if paths:
        save.assert_called_once_with(tmp_path, paths, "receipts")
    else:
        save.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))

# codechi:test zut
from unittest.mock import patch

import pytest

from dan.testing.zone import fake_tree
from dan.zone.pytest_walk import pytest_walk


@pytest.mark.parametrize("files,folders,skip_dirs,early,expected", [
    pytest.param(
        ["z/test_z.py", "a/deep/test_d.py", "a/z_test.py", "a/test_a.py", "a/notes.py", "test_root.py"],
        ["empty"], set(), False,
        [(".", ["test_root.py"]), ("a", ["test_a.py", "z_test.py"]), ("a/deep", ["test_d.py"]),
         ("empty", []), ("z", ["test_z.py"])], id="sorted-depth-first"),
    pytest.param(
        [".hidden/test_h.py", "visible/.nested/test_n.py", "visible/test_v.py"], [], set(), False,
        [(".", []), ("visible", ["test_v.py"])], id="dot-folders"),
    pytest.param(
        ["build/test_b.py", "__pycache__/test_c.py", "other/test_o.py"], [], {"build"}, False,
        [(".", []), ("__pycache__", ["test_c.py"]), ("other", ["test_o.py"])], id="custom-skip-dirs"),
    pytest.param(
        ["test_root.py", "later/test_l.py"], [], set(), True,
        [(".", ["test_root.py"])], id="lazy-first-folder"),
])
def test_pytest_walk(zone_ports, tmp_path, files, folders, skip_dirs, early, expected):
    folder = tmp_path / "tree"
    zone_ports.files.ensure_folder(folder)
    fake_tree(zone_ports.files, folder, dict.fromkeys(files, ""))
    for name in folders:
        zone_ports.files.ensure_folder(folder / name)
    list_folder = zone_ports.files.list_folder
    with patch.object(zone_ports.files, "list_folder", side_effect=lambda path: list(reversed(list_folder(path)))) as listed:
        result = pytest_walk(folder, skip_dirs=skip_dirs, ports=zone_ports)
        assert ([next(result)] if early else list(result)) == expected
        if early:
            assert listed.call_count == 1

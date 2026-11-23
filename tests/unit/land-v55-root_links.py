"""Root links in fresh folders on the real filesystem."""
import importlib
import os
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_root_links")


@pytest.mark.parametrize(
    "target, expected, existing",
    [
        pytest.param("{root}/moot/current", lambda root: f"{root}/moot/current", None, id="root"),
        pytest.param("{home}/x", lambda root: f"{root}/team/x", None, id="home"),
        pytest.param("~/y", lambda root: os.path.expanduser("~/y"), None, id="tilde"),
        pytest.param("/abs/z", lambda root: "/abs/z", None, id="absolute"),
        pytest.param("{root}/moot/current", lambda root: f"{root}/first", "first", id="existing"),
    ],
)
def test_root_links(target, expected, existing, tmp_path):
    team = SimpleNamespace(root=tmp_path, m={"root_links": {"moot-pin": target}})
    tree = tmp_path / "wo" / "app" / "w"
    if existing:
        tree.parent.mkdir(parents=True)
        (tree.parent / "moot-pin").symlink_to(f"{tmp_path}/first")
    cl.root_links(team, tree)
    assert os.readlink(tree.parent / "moot-pin") == expected(tmp_path)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

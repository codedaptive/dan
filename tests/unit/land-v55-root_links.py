"""Root links in fresh folders on the real filesystem."""
import importlib
import os
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_root_links")


@pytest.mark.parametrize(
    "target, expected",
    [
        pytest.param("{root}/moot/current", lambda root: f"{root}/moot/current", id="root"),
        pytest.param("{home}/x", lambda root: f"{root}/team/x", id="home"),
        pytest.param("~/y", lambda root: os.path.expanduser("~/y"), id="tilde"),
        pytest.param("/abs/z", lambda root: "/abs/z", id="absolute"),
    ],
)
def test_root_links(target, expected, tmp_path):
    team = SimpleNamespace(root=tmp_path, m={"root_links": {"moot-pin": target}})
    tree = tmp_path / "wo" / "app" / "w"
    cl.root_links(team, tree)
    assert os.readlink(tree.parent / "moot-pin") == expected(tmp_path)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

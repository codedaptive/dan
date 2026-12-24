# codechi:test zit
from types import SimpleNamespace

import pytest
from dan.landing.wo_trees.links import root_links
from dan.testing.landing_folders import memory


@pytest.mark.parametrize(
    "target, expected, existing",
    [
        pytest.param("{root}/moot/current", lambda root: f"{root}/moot/current", None, id="root"),
        pytest.param("{home}/x", lambda root: f"{root}/team/x", None, id="home"),
        pytest.param("~/y", lambda root: "/home/user/y", None, id="tilde"),
        pytest.param("/abs/z", lambda root: "/abs/z", None, id="absolute"),
        pytest.param("{root}/moot/current", lambda root: f"{root}/first", "first", id="existing"),
    ],
)
def test_root_links(target, expected, existing):
    ports = memory()
    tmp_path = ports.here.parent
    team = SimpleNamespace(root=tmp_path, m={"root_links": {"moot-pin": target}})
    tree = tmp_path / "wo" / "app" / "w"
    if existing:
        ports.files.ensure_folder(tree.parent)
        ports.files.symlink(tree.parent / "moot-pin", f"{tmp_path}/first")
    root_links(ports, team, tree)
    assert ports.files.link_target(tree.parent / "moot-pin") == expected(tmp_path)

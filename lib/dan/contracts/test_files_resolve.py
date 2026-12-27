# codechi:test zit
import pytest

from dan.ports.files import Files


@pytest.mark.parametrize(
    "folders,links,path,expected",
    [
        pytest.param(("a/b", "t"), (("a/link", "t"),), "a/b/../link/x", "t/x", id="link-after-parent"),
        pytest.param(("r", "c", "q/deep"), (("c/l1", "q/deep"), ("r/l2", "c/l1")),
                     "r/l2/../x", "q/x", id="chain-before-parent"),
    ],
)
def test_resolve_through_parent(files: Files, record_folder, link_tree, folders, links, path, expected):
    link_tree(folders, links)
    assert files.resolve(record_folder / path) == record_folder / expected
    assert files.realpath(record_folder / path) == str(record_folder / expected)

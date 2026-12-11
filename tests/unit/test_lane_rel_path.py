import pytest

from lane_rel_path import lane_rel_path


@pytest.mark.parametrize("path, expected", [
    ("./x", "x"), ("x/", "x"), ("x/./y", "x/y"), (".", "."), ("./", "."),
    ("{root}/x/y", "x/y"), ("{root}", "."), ("{parent}/other/./x/", "{parent}/other/x"),
], ids=["dot-prefix", "trailing-slash", "inner-dot", "dot", "dot-slash", "absolute-child", "absolute-root",
        "absolute-outside-root-normalized"])
def test_paths_relative_to_root(tmp_path, path, expected):
    places = {"{root}": str(tmp_path), "{parent}": str(tmp_path.parent)}
    for name, value in places.items():
        path, expected = path.replace(name, value), expected.replace(name, value)
    assert lane_rel_path(path, tmp_path) == expected


def test_resolved_child_matches_unresolved_root(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    assert lane_rel_path(str(real.resolve() / "x"), link) == "x"

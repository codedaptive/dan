# codechi:test zut
import pytest

from dan.paths.skipped_folder import skipped_folder


@pytest.mark.parametrize(
    ("name", "skip_dirs", "expected"),
    [
        pytest.param(".git", None, True, id="hidden-default"),
        pytest.param("src", None, False, id="ordinary-default"),
        pytest.param("__pycache__", None, False, id="cache-default"),
        pytest.param("__pycache__", {"__pycache__"}, True, id="cache-listed"),
        pytest.param("node_modules", {"node_modules", "cargo-target"}, True, id="listed"),
        pytest.param("Node_modules", {"node_modules"}, False, id="case-sensitive"),
        pytest.param("a.b", None, False, id="dot-not-first"),
    ],
)
def test_skipped_folder(name, skip_dirs, expected):
    result = skipped_folder(name) if skip_dirs is None else skipped_folder(name, skip_dirs)
    assert result is expected, name

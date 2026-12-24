# codechi:test zut
import pytest

from dan.paths.nested_test_file import is_nested_test


@pytest.mark.parametrize(
    ("path", "skip_dirs", "expected"),
    [
        ("a/test_x.py", None, True),
        ("a/b/x_test.py", None, True),
        ("test_x.py", None, False),
        ("x_test.py", None, False),
        ("a/helper.py", None, False),
        ("a/test_x.sh", None, False),
        ("a/Test_x.py", None, False),
        ("a/__pycache__/test_x.py", None, True),
        ("a/__pycache__/test_x.py", {"__pycache__"}, False),
        ("a/.hidden/test_x.py", None, False),
        ("node_modules/test_x.py", {"node_modules", "cargo-target"}, False),
        ("a/b/test_x.py", {"node_modules"}, True),
    ],
)
def test_is_nested_test(path, skip_dirs, expected):
    result = is_nested_test(path) if skip_dirs is None else is_nested_test(path, skip_dirs)
    assert result is expected, path

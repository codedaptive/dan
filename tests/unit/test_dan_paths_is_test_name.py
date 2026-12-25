# codechi:test zut
import pytest

from dan.paths.is_test_name import is_test_name


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("test_x.py", True),
        ("x_test.py", True),
        ("a/b/test_x.py", True),
        ("helper.py", False),
        ("test_x.sh", False),
        ("Test_x.py", False),
    ],
)
def test_is_test_name(name, expected):
    result = is_test_name(name)
    assert result is expected

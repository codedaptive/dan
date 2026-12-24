# codechi:test rit
"""Unit contracts for validation path ownership."""

from types import SimpleNamespace

import dan.landing.owners.paths as subject
import pytest
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "zones,paths,expected",
    [
        pytest.param({"data": ["."], "training": ["."]}, ("tests/x.py",), "orc", id="root-tie"),
        pytest.param({"data": [""], "training": ["."]}, ("tests/x.py",), "orc", id="empty-root-tie"),
        pytest.param({"data": ["."], "app": ["src/app"]}, ("src/app/t.py",), "app", id="longer"),
        pytest.param({"a": ["tests"], "b": ["tests"]}, ("tests/a.py",), "orc", id="tie"),
        pytest.param({"a": ["tests/unit/land-*.py"], "b": ["tests"]}, ("tests/unit/land-x.py",), "a", id="glob"),
        pytest.param({"a": ["src"]}, ("lib/x",), None, id="unowned"),
        pytest.param({"a": ["tests", "tests"]}, ("tests/a.py",), "a", id="duplicate"),
        pytest.param({"a": ["src/a.py"], "b": ["src"]}, ("src/a.py",), "a", id="file"),
        pytest.param({"a": ["src/app"], "b": ["src"]}, ("src/apple/a.py",), "b", id="boundary"),
        pytest.param(
            {"data": ["."], "app": ["tests/unit"]},
            ("tests.unit.test_x", "tests/unit/test_x.py"),
            "app",
            id="multi-specific",
        ),
        pytest.param({"a": ["x.py"], "b": ["."]}, ("x.py", "x/py.py"), "a", id="multi-file"),
        pytest.param({"a": ["tests"], "b": ["tests"]}, ("p", "tests/p.py"), "orc", id="multi-tie"),
        pytest.param({"a": ["src"]}, ("lib/x", "lib/x.py"), None, id="multi-unowned"),
    ],
)
def test_path_owner(ports, zones, paths, expected):
    assert subject.path_owner(ports, SimpleNamespace(zones=zones), *paths) == expected

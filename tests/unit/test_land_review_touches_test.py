# codechi:test zut
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

from types import SimpleNamespace
from unittest.mock import patch

import dan.landing.validation.changes as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize("v55", [False, True])
def test_docs_do_not_touch(ports, v55):
    team = SimpleNamespace(v55=v55, c=lambda key, default: default)
    assert subject.touches_test(ports, team, "/tree", "src/test.py", ["docs/x.md"]) is False


@pytest.mark.parametrize("v55", [False, True])
def test_changed_test_itself_touches(ports, v55):
    team = SimpleNamespace(v55=v55, c=lambda key, default: default)
    assert subject.touches_test(ports, team, "/tree", "tests/unit/a.py", ["tests/unit/a.py"]) is True


@pytest.mark.parametrize(
    "name,zone,reached,expected",
    [
        ("unit tests (tests/unit)", "app", None, True),
        ("unit tests (tests/unit)", "app", ["x"], True),
        ("unit tests (tests/unit)", "app", [], False),
        ("validation tests (tests/validation)", "orc", [], False),
    ],
)
def test_folder_reaching_tests(ports, name, zone, reached, expected):
    team = SimpleNamespace(c=lambda key, default: default)
    with (
        patch.object(ports, "reaching_tests", return_value=reached),
        patch.object(ports, "reach", return_value=[]),
        patch.object(ports, "validation_zone", return_value=zone),
    ):
        assert subject.touches_test(ports, team, "/tree", name, ["src/a.py"]) is expected


@pytest.mark.parametrize(
    "zone,reached,expected", [("app", ["app"], True), ("app", ["other"], False), ("orc", [], True)]
)
def test_zone_reach_and_orchestrator(ports, zone, reached, expected):
    team = SimpleNamespace(c=lambda key, default: default)
    with patch.object(ports, "validation_zone", return_value=zone), patch.object(
        ports, "reach_with_unplaced", return_value=(reached, []), create=True
    ):
        assert subject.touches_test(ports, team, "/tree", "case", ["src/a.py"]) is expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'git', 'reach_with_unplaced', 'validation_zone')

# codechi:test zut
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

from types import SimpleNamespace
from unittest.mock import patch

import dan.landing.validation.changes as subject
import pytest
from dan.testing.landing_jobs import isolate
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize("v55", [False, True])
@pytest.mark.parametrize(
    "files,expected",
    [
        ([], "P"),
        (["docs/a.md", "tests/unit/a.py"], "P"),
        (["src/a.py"], None),
        (["tests/validation/a.py"], None),
        (None, None),
    ],
)
def test_file_classification(ports, v55, files, expected):
    team = SimpleNamespace(v55=v55, c=lambda key, default: default)
    rows = [{"commit": "P", "result": "pass", "tests": []}]
    with (
        patch.object(subject, "changed_since", return_value=files, create=True),
        patch.object(
            subject,
            "folder_kind",
            side_effect=lambda p: "validation" if str(p).startswith("tests/validation/") else "unit",
            create=True,
        ),
    ):
        assert subject.unchanged_since_pass(ports, team, rows, "C") == expected


def test_no_passing_history_runs(ports):
    team = SimpleNamespace(c=lambda key, default: default)
    assert subject.unchanged_since_pass(ports, team, [], "C") is None


def test_last_pass_is_the_newest_passing_run(ports):
    # F, the newest run, failed: the last pass is P, and P..C has product code, so C runs.
    team = SimpleNamespace(c=lambda key, default: default)
    rows = [{"commit": "P", "result": "pass", "tests": []}, {"commit": "F", "result": "fail", "tests": []}]
    changed = {"P": ["app/x.py"], "F": ["README.md"]}
    with patch.object(subject, "changed_since", side_effect=lambda deps, team, base, C: changed[base], create=True):
        assert subject.unchanged_since_pass(ports, team, rows, "C") is None


def test_validation_folder_outside_default_path_runs(ports):
    team = SimpleNamespace(c=lambda key, default: default)
    rows = [{"commit": "P", "result": "pass", "tests": []}]
    with (
        patch.object(subject, "changed_since", return_value=["packages/foo/validation/test_a.py"], create=True),
        patch.object(subject, "folder_kind", return_value="validation", create=True),
    ):
        assert subject.unchanged_since_pass(ports, team, rows, "C") is None


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'git', 'reach', 'validation_zone')

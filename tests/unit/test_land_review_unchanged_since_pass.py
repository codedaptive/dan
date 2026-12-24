# codechi:test zut
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

from types import SimpleNamespace
from unittest.mock import patch

import dan.landing.validation.changes as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401

REAL = [{"name": "tests/validation/test_v.py", "result": "pass"}]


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
    rows = [{"commit": "P", "result": "pass", "tests": REAL}]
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


@pytest.mark.parametrize(
    "rows,expected",
    [
        ([{"commit": "H", "result": "pass", "seconds": 0, "tests": []}], None),
        ([{"commit": "H", "result": "pass", "seconds": 0, "tests": [], "skipped": True, "last_pass": "Q"}], None),
        ([{"commit": "P", "result": "pass", "tests": REAL},
          {"commit": "H", "result": "pass", "seconds": 0, "tests": [], "skipped": True, "last_pass": "P"}], "P"),
        ([{"commit": "P", "result": "pass", "tests": REAL}, {"commit": "H", "result": "pass", "tests": []}], "P"),
    ],
    ids=["hollow-pass", "skipped-pass", "real-before-skipped", "real-before-hollow"],
)
def test_hollow_pass_is_not_skipped_from(ports, rows, expected):
    team = SimpleNamespace(c=lambda key, default: default)
    with patch.object(subject, "changed_since", return_value=[], create=True):
        assert subject.unchanged_since_pass(ports, team, rows, "C") == expected


def test_no_passing_history_runs(ports):
    team = SimpleNamespace(c=lambda key, default: default)
    assert subject.unchanged_since_pass(ports, team, [], "C") is None


def test_last_pass_is_the_newest_passing_run(ports):
    team = SimpleNamespace(c=lambda key, default: default)
    rows = [{"commit": "P", "result": "pass", "tests": REAL}, {"commit": "F", "result": "fail", "tests": []}]
    changed = {"P": ["app/x.py"], "F": ["README.md"]}
    with patch.object(subject, "changed_since", side_effect=lambda deps, team, base, C: changed[base], create=True):
        assert subject.unchanged_since_pass(ports, team, rows, "C") is None


def test_validation_folder_outside_default_path_runs(ports):
    team = SimpleNamespace(c=lambda key, default: default)
    rows = [{"commit": "P", "result": "pass", "tests": REAL}]
    with (
        patch.object(subject, "changed_since", return_value=["packages/foo/validation/test_a.py"], create=True),
        patch.object(subject, "folder_kind", return_value="validation", create=True),
    ):
        assert subject.unchanged_since_pass(ports, team, rows, "C") is None


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'git', 'reach_with_unplaced', 'validation_zone')

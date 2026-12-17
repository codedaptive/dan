# codechi:test rit
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

import dan.landing.validation.changes as subject
import pytest


@pytest.mark.parametrize(
    "later_rows",
    [
        [
            {"commit": "failure", "result": "fail", "tests": [{"name": "a", "result": "load"}]},
            {"commit": "skip", "result": "pass", "skipped": True, "tests": []},
        ],
        [{"commit": "counted", "result": "pass", "tests": [{"name": "a", "result": "load"}]}],
    ],
    ids=["failed-load-and-skip", "counted-load"],
)
def test_history_ignores_skips_and_explicit_load(later_rows):
    rows = [{"commit": "old", "result": "pass", "tests": [{"name": "a", "result": "pass"}]}] + later_rows
    assert subject.load_history(rows, "a") == "old"


def test_history_unlisted_test_in_passing_run():
    assert subject.load_history([{"commit": "p", "result": "pass", "tests": []}], "a") == "p"


def test_history_ignores_nonvalidation_results():
    assert (
        subject.load_history([{"commit": "p", "result": "error", "tests": [{"name": "a", "result": "pass"}]}], "a")
        is None
    )

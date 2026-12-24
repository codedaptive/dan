# codechi:test rit
import pytest


@pytest.mark.parametrize("manifest,expected", [
    (None, "docs-review"), ({}, "docs-review"), ({"seats": {"docs_review": ""}}, "docs-review"),
    ({"seats": {"docs_review": "Reader"}}, "Reader")])
def test_docs_review_seat_name(manifest, expected):
    from dan.scheduler.runtime_docs_review import docs_review_seat_name
    assert docs_review_seat_name(manifest) == expected

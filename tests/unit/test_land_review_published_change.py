# codechi:test zut
"""Published change lookup contracts."""

from types import SimpleNamespace

import dan.landing.review.publications as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def rows(monkeypatch):
    data = [
        {"change_id": "abcdef", "commit": "old"},
        {"change_id": "abcdef", "commit": "new"},
        {"change_id": "abcxyz", "commit": "other"},
    ]
    monkeypatch.setattr(subject, "published_rows", lambda deps, team: data)
    return SimpleNamespace()


@pytest.mark.parametrize(
    "change, expected",
    [
        pytest.param("abcdef", {"change_id": "abcdef", "commit": "new"}, id="exact-last"),
        pytest.param("abcde", {"change_id": "abcdef", "commit": "new"}, id="unique-prefix"),
        pytest.param("missing", None, id="no-match"),
    ],
)
def test_published_change(ports, rows, change, expected):
    assert subject.published_change(ports, rows, change) == expected


def test_ambiguous_different_ids_die(ports, rows, capsys):
    with pytest.raises(SystemExit):
        subject.published_change(ports, rows, "abc")
    assert "ambiguous" in capsys.readouterr().err


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now')

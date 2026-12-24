# codechi:test zit
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

from types import SimpleNamespace

import dan.landing.validation.log as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


def test_missing_log_has_no_rows(ports, tmp_path):
    assert subject.load_log_rows(ports, SimpleNamespace(dir=tmp_path)) == []


def test_all_log_rows_in_order(ports, tmp_path):
    ports.files.write_text(
        (tmp_path / "load-failures.jsonl"), '{"kind":"load failure","test":"a"}\n{"kind":"fix request","test":"a"}\n'
    )
    assert subject.load_log_rows(ports, SimpleNamespace(dir=tmp_path)) == [
        {"kind": "load failure", "test": "a"},
        {"kind": "fix request", "test": "a"},
    ]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now', 'validation_zone')

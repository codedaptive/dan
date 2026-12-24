# codechi:test zit
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

import json
from types import SimpleNamespace

import dan.landing.validation.log as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


def test_appends_json_lines_without_overwriting(ports, tmp_path):
    team = SimpleNamespace(dir=tmp_path)
    path = tmp_path / "load-failures.jsonl"
    ports.files.write_text(path, '{"kind":"old"}\n')
    subject.append_load_log(ports, team, {"kind": "load failure", "test": "a"})
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [
        {"kind": "old"},
        {"kind": "load failure", "test": "a"},
    ]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now', 'validation_zone')

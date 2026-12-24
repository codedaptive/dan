# codechi:test zit
"""Post-publication review records."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.publications as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def unit(ports, tmp_path, monkeypatch):
    ports.session = "Alice"
    monkeypatch.setattr(subject, "owners", Mock(return_value=["Alice"]))
    monkeypatch.setattr(
        subject, "published_change", Mock(return_value={"change_id": "fullchange", "commit": "commit"}), raising=False
    )
    monkeypatch.setattr(ports, "now", lambda: "now")
    return SimpleNamespace(
        team=SimpleNamespace(v55=True, dir=tmp_path, m={}, c=lambda key, default: default),
        args=SimpleNamespace(feature="full"),
    )


@pytest.mark.parametrize(
    "case, expected",
    [
        pytest.param("non-owner", "not a reviewer after publish", id="non-owner"),
        pytest.param("unpublished", "not a published change", id="unpublished"),
    ],
)
def test_reviewed_refuses(ports, unit, capsys, case, expected):
    if case == "non-owner":
        subject.owners.return_value = []
    else:
        subject.published_change.return_value = None
    with pytest.raises(SystemExit):
        subject.change_reviewed(ports, unit.team, unit.args)
    assert expected in capsys.readouterr().err


def test_review_appends_row(ports, unit, capsys):
    path = unit.team.dir / "v55-reviewed.jsonl"
    ports.files.write_text(path, '{"time":"earlier","change_id":"other","by":"Bob"}\n')
    subject.change_reviewed(ports, unit.team, unit.args)
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [
        {"time": "earlier", "change_id": "other", "by": "Bob"},
        {"time": "now", "change_id": "fullchange", "by": "Alice"},
    ]
    assert capsys.readouterr().out == "fullchange: reviewed by Alice\n"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now')

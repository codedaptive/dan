# codechi:test zut
"""Layer changes compare the published commit with its parent."""

from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.change_layers as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "change, current, parent, expected",
    [
        pytest.param(
            {"change_id": "fullchange", "commit": "commit123456"},
            (
                ["a", "b", "c"],
                [
                    {"from": "a", "to": "b", "manifest": "a/Cargo.toml:9"},
                    {"from": "a", "to": "c", "manifest": "a/Cargo.toml:3"},
                ],
            ),
            (["c", "b", "a"], [{"from": "a", "to": "b", "manifest": "a/Cargo.toml:2"}]),
            (
                ["a", "b", "c"],
                "commit123456",
                "commit123456 (new since commit1234^, change fullchange)",
                [{"from": "a", "to": "c", "manifest": "a/Cargo.toml:3"}],
            ),
            id="only-new",
        ),
        pytest.param(
            {"change_id": "ch", "commit": "c1"},
            (
                ["libs", "apps"],
                [
                    {"from": "libs/a", "to": "apps/b", "manifest": "libs/a/Cargo.toml:2"},
                    {"from": "libs/c", "to": "apps/d", "manifest": "libs/c/Cargo.toml:4"},
                ],
            ),
            ([], []),
            (
                ["libs", "apps"],
                "c1",
                "c1 (new since c1^, change ch)",
                [
                    {"from": "libs/a", "to": "apps/b", "manifest": "libs/a/Cargo.toml:2"},
                    {"from": "libs/c", "to": "apps/d", "manifest": "libs/c/Cargo.toml:4"},
                ],
            ),
            id="no-parent",
        ),
    ],
)
def test_report_new_violations(ports, monkeypatch, change, current, parent, expected):
    team = SimpleNamespace()
    monkeypatch.setattr(subject, "published_change", Mock(return_value=change), raising=False)
    monkeypatch.setattr(subject, "manifest_at", Mock(return_value={}), raising=False)
    layers = Mock(side_effect=[current, parent])
    monkeypatch.setattr(ports, "layer_violations", layers)
    assert subject.change_layer_changes(ports, team, "full") == expected
    assert [c.args[1] for c in layers.call_args_list] == [change["commit"], change["commit"] + "^"]


def test_unpublished_change_dies_before_reading_manifests(ports, monkeypatch):
    class DieCalled(Exception):
        pass

    team = SimpleNamespace()
    published = Mock(return_value=None)
    die = Mock(side_effect=DieCalled)
    manifests = Mock()
    layers = Mock()
    monkeypatch.setattr(subject, "published_change", published)
    monkeypatch.setattr(ports, "die", die)
    monkeypatch.setattr(subject, "manifest_at", manifests)
    monkeypatch.setattr(ports, "layer_violations", layers)

    with pytest.raises(DieCalled):
        subject.change_layer_changes(ports, team, "full")

    published.assert_called_once_with(ports, team, "full")
    die.assert_called_once_with("full: not a published change")
    manifests.assert_not_called()
    layers.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'die', 'git', 'layer_violations')

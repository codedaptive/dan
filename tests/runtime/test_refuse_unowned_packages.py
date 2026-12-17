# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.runtime.packages import Packages


@pytest.fixture
def codeteam():
    return Packages(SimpleNamespace())


def test_refusal_passes_team_arguments_and_reports_all_lines(codeteam, monkeypatch, tmp_path):
    team = SimpleNamespace(repo=tmp_path, base="main", lane_specs=[{"path": "docs"}])
    calls = []

    def packages(*args):
        calls.append(args)
        return ["a has no lane; its code would fall to the orc zone",
                "b has no lane; its code would fall to the orc zone"]

    monkeypatch.setattr(codeteam, "unowned_packages", packages)
    with pytest.raises(SystemExit) as error:
        codeteam.refuse_unowned_packages(team)
    assert calls == [(tmp_path, "main", [{"path": "docs"}])]
    assert "a has no lane; its code would fall to the orc zone" in str(error.value)
    assert "b has no lane; its code would fall to the orc zone" in str(error.value)


def test_no_unowned_packages_returns_none(codeteam, monkeypatch, tmp_path):
    team = SimpleNamespace(repo=tmp_path, base="main", lane_specs=[])
    monkeypatch.setattr(codeteam, "unowned_packages", lambda *args: [])
    assert codeteam.refuse_unowned_packages(team) is None

# codechi:test zut
"""Unit contracts for validation of finding and slow-follow-up fix identifiers."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import dan.landing.review.fixes as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def unit(ports, monkeypatch):
    team = SimpleNamespace(dir=Path("/unused"), manifest="team.toml")
    findings = {
        "f#1": {"id": "f#1", "state": "open"},
        "f#2": {"id": "f#2", "state": "closed"},
        "f#3": {"id": "f#3", "state": "dropped"},
    }
    find = Mock(side_effect=lambda team, fid: findings.get(fid))
    slow = Mock(return_value=[{"id": "slow#1", "state": "open"}, {"id": "slow#2", "state": "closed"}])
    monkeypatch.setattr(ports, "find_finding", find)
    monkeypatch.setattr(ports, "load_slow_tests", slow)
    return SimpleNamespace(team=team, find=find, slow=slow)


@pytest.mark.parametrize(
    "fixes, finds, slow_read",
    [
        pytest.param(["f#1"], ["f#1"], False, id="open-finding"),
        pytest.param(["slow#1"], [], True, id="open-slow-followup"),
        pytest.param(None, [], False, id="none"),
        pytest.param([], [], False, id="empty"),
    ],
)
def test_open_or_no_ids_pass(ports, unit, fixes, finds, slow_read):
    assert subject.check_fix_ids(ports, unit.team, fixes) is None
    assert unit.find.call_args_list == [call(unit.team, fid) for fid in finds]
    assert unit.slow.call_args_list == ([call(unit.team)] if slow_read else [])


@pytest.mark.parametrize(
    "fid, message",
    [
        pytest.param(
            "f#2", "--fixes f#2: no open finding f#2 (codeteam-land team.toml findings --open)\n", id="finding-closed"
        ),
        pytest.param(
            "f#3", "--fixes f#3: no open finding f#3 (codeteam-land team.toml findings --open)\n", id="finding-dropped"
        ),
        pytest.param(
            "f#9", "--fixes f#9: no open finding f#9 (codeteam-land team.toml findings --open)\n", id="finding-unknown"
        ),
        pytest.param(
            "slow#2",
            "--fixes slow#2: no open slow-tests follow-up slow#2 (/unused/slow-tests.json)\n",
            id="slow-closed",
        ),
        pytest.param(
            "slow#9",
            "--fixes slow#9: no open slow-tests follow-up slow#9 (/unused/slow-tests.json)\n",
            id="slow-unknown",
        ),
    ],
)
def test_non_open_id_dies_with_message(ports, unit, capsys, fid, message):
    with pytest.raises(SystemExit) as exc:
        subject.check_fix_ids(ports, unit.team, [fid])
    assert exc.value.code == 5
    assert capsys.readouterr().err == message


def test_validation_stops_at_first_bad_id_in_order(ports, unit, capsys):
    with pytest.raises(SystemExit) as exc:
        subject.check_fix_ids(ports, unit.team, ["f#1", "f#2", "f#9"])
    assert exc.value.code == 5
    assert capsys.readouterr().err == "--fixes f#2: no open finding f#2 (codeteam-land team.toml findings --open)\n"
    assert unit.find.call_args_list == [call(unit.team, "f#1"), call(unit.team, "f#2")]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'FindingsLock', 'find_finding', 'load_slow_tests', 'save_record')

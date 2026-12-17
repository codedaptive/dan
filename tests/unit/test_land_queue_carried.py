# codechi:test zit
"""checked_members refuses a landing set with carried_check's text before it checks any member (Orc-Codegraph #4653,
D559). A zone unit test of codeteam-land: the check, the records and the member checks are fakes; nothing touches a
repo."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue.members import checked_members
from dan.landing.queue import members as queue_members
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports


class Refused(Exception):
    pass


def refuse(msg, code=1):
    raise Refused(msg)


def checked(answer):
    """checked_members over one record with carried_check answering `answer`: (refusal text or None, the team and
    the faked entry_path, what carried_check was given, whether a member was checked)."""
    rec = {"wo": "comment", "zone": "a", "tree": "/t/comment"}
    team = SimpleNamespace(wo=lambda wo: rec, save_wo=Mock(), m={})
    check = Mock(return_value=answer)
    member, queue = Mock(return_value=[]), Mock(return_value=None)
    team.open_records = Mock()
    try:
        ports = queue_ports()
        ports.carried_check = check
        ports.entry_path = queue
        ports.open_records = team.open_records
        ports._refuse_unlandable_set = lambda t, names: [t.wo(name) for name in names]
        ports.put_back_set_merge = Mock()
        ports.die = refuse
        ports.check_work_order = member
        ports.no_build_kind = Mock(return_value='docs-only')
        ports._prove_units = Mock()
        checked_members(team, ['comment'], ports=ports)
        text = None
    except Refused as stop:
        text = str(stop)
    return text, (team, queue), check.call_args.args, member.called


def test_a_set_that_carries_commits_is_refused_before_any_member_is_checked():
    text, _, _, member_checked = checked("comment carries unlanded commits of open work order host (c2)")
    assert text == "comment carries unlanded commits of open work order host (c2)"
    assert not member_checked


def test_the_check_gets_the_team_the_sets_records_and_the_land_tools_own_readers():
    _, (team, queue), (given_team, records, open_records, entry_path), _ = checked(None)
    assert given_team is team
    assert [rec["wo"] for rec in records] == ["comment"]
    assert open_records(team) is team.open_records.return_value
    assert entry_path(team, 'comment') is None
    queue.assert_called_once_with(team, "comment")


def test_a_set_that_carries_nothing_goes_on_to_its_member_checks():
    text, _, _, member_checked = checked(None)
    assert text is None and member_checked


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_members, '_prove_units', '_refuse_unlandable_set', 'check_work_order', 'die', 'entry_path', 'no_build_kind', 'open_records', 'put_back_set_merge')

# codechi:test zit
"""Public names stay stable on retry and generated messages omit commit IDs."""
import json
import re
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.documents.names import reland_name
from dan.landing.v2_move import migrate
from dan.testing.landing_review import review_case

ORIG = "0123456789abcdef0123456789abcdef01234567"
OTHER = "fedcba9876543210fedcba9876543210fedcba98"


@pytest.mark.parametrize("records,zone,want,check_no_hash", [
    ({}, "a", "v2-reland-a-1", True),
    ({"v2-reland-a-1.json": {"reland_of": OTHER}, "v2-reland-a-2.retired.json": {},
      "v2-reland-a-3.landed.json": {"reland_of": "x"}, "v2-reland-b-4.json": {}}, "a", "v2-reland-a-4", False),
    ({"v2-reland-a-1.json": {"reland_of": OTHER}, "v2-reland-a-2.retired.json": {},
      "v2-reland-a-3.landed.json": {"reland_of": "x"}, "v2-reland-b-4.json": {}}, "b", "v2-reland-b-1", False),
    ({"v2-reland-a-1.json": {"reland_of": ORIG}}, "a", None, False),
    ({"v2-reland-a-1.landed.json": {"reland_of": ORIG}}, "a", None, False),
    ({"v2-reland-a-1.retired.json": {"reland_of": ORIG}}, "a", "v2-reland-a-2", False),
    ({"v2-reland-a-01234567.json": {}}, "a", None, False),
    ({"v2-reland-a-01234567.landed.json": {}}, "a", None, False),
], ids=["first", "used-a", "used-b", "open", "landed", "retired", "old-open", "old-landed"])
def test_reland_name(shared_files, records, zone, want, check_no_hash):
    team, ports = review_case(shared_files)
    for filename, row in records.items():
        shared_files.write_text(team.dir / "wo" / filename, json.dumps(row))
    name = reland_name(ports, team, zone, ORIG)
    assert name == want
    if check_no_hash:
        assert not re.search("[0-9a-f]{7,}", name)


@pytest.mark.parametrize("zone,recipient", [("orc", "Orc-Custom"), ("app", "Coord-app")])
def test_reland_notice_names_the_original_work_and_recipient(shared_files, monkeypatch, zone, recipient):
    team, ports = review_case(shared_files)
    team.zones = {"app": ["app"]}
    ports.zone_coordinator = Mock(return_value=recipient)
    wo = f"v2-reland-{zone}-1"
    monkeypatch.setattr(migrate, "v2_layout", Mock(return_value=("exchange", "lane/", {}, [])))
    monkeypatch.setattr(migrate, "exchange_reverts", Mock(return_value=[(OTHER, zone, ORIG)]))
    monkeypatch.setattr(migrate, "out", Mock(return_value="tip"))
    monkeypatch.setattr(migrate, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    create = Mock(side_effect=lambda p, t, z, name, **kw: t.save_wo(dict(wo=name, tree="/tree")))
    monkeypatch.setattr(migrate, "wo_cut_git", create)
    with pytest.raises(SystemExit) as done:
        migrate.cmd_migrate(ports, team, SimpleNamespace(step="reverts"))
    assert done.value.code == 0 and team.wo(wo)["reland_of"] == ORIG
    create.assert_called_once_with(ports, team, zone, wo, staff_as_orc=True)
    ports.zone_coordinator.assert_called_once_with(team, zone)
    [notice] = team.notify.call_args_list
    assert notice.args[:2] == (recipient, "NOTE")
    assert all(part in notice.args[2] for part in (ORIG[:10], "/tree", "Finish it there",
                                                f"it lands with its zone's squash (codeteam-land squash {zone})."))


def test_reland_message_uses_the_work_order_name(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    team.zones = {"a": ["a"]}
    ports.zone_coordinator = Mock(return_value="Coord-a")
    git = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(migrate, "git", git)
    monkeypatch.setattr(migrate, "out", lambda p, repo, cmd, *args: f'Revert "w"\n\nThis reverts commit {ORIG}.' if cmd == "log" else "tip")
    monkeypatch.setattr(migrate, "wo_cut_git", lambda p, t, zone, wo, **kwargs: t.save_wo({"wo": wo, "tree": "/tree"}))
    monkeypatch.setattr(migrate, "v2_layout", Mock(return_value=("exchange", "lane/", {}, [])))
    monkeypatch.setattr(migrate, "exchange_reverts", Mock(return_value=[(OTHER, "a", ORIG)]))
    with pytest.raises(SystemExit) as exc:
        migrate.cmd_migrate(ports, team, SimpleNamespace(step="reverts"))
    assert exc.value.code == 0
    message = git.call_args.args[-1]
    assert "as v2-reland-a-1." in message and ORIG not in message and "Made-By: codeteam-land" not in message

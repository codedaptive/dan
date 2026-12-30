# codechi:test zit
"""Public names stay stable on retry and generated messages omit commit IDs."""
import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.docs_pass import promotion
from dan.landing.documents.names import reland_name, stamp_name
from dan.landing.recheck import commands
from dan.landing.review import merge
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


def test_stamp_lookup_is_read_only_and_new_names_survive_day_change(shared_files):
    team, ports = review_case(shared_files)
    assert stamp_name(ports, team, ORIG) is None
    assert not shared_files.exists(team.dir / "docs-stamp-names.json")
    first = stamp_name(ports, team, ORIG, new=True)
    second = stamp_name(ports, team, OTHER, new=True)
    assert first.endswith("-1") and second == first[:-1] + "2"
    assert not re.search("[0-9a-f]{7,}", first)
    ports.clock.sleep(86400)
    assert stamp_name(ports, team, ORIG, new=True) == stamp_name(ports, team, ORIG) == first


def test_old_stamp_keeps_its_name(shared_files):
    team, ports = review_case(shared_files)
    name = "docs-stamp-" + ORIG[:10]
    shared_files.write_text(team.dir / "wo" / f"{name}.landed.json", "{}")
    assert stamp_name(ports, team, ORIG, new=True) == stamp_name(ports, team, ORIG) == name


def test_stamp_retry_and_retired_number(shared_files, tmp_path):
    _, ports = review_case(shared_files)
    team = SimpleNamespace(m={}, dir=tmp_path)
    ports.files.ensure_folder(tmp_path / "wo")
    stamp = stamp_name(ports, team, "abcdef", True)
    assert stamp.endswith("-1")
    assert stamp_name(ports, team, "abcdef") == stamp
    ports.files.write_text(tmp_path / "wo" / "v2-reland-z-1.retired.json", "{}")
    assert reland_name(ports, team, "z", "original") == "v2-reland-z-2"


def test_stamp_disabled_or_submitted_without_waiting(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    ports.python, ports.here = "python", Path("/bin")
    assert promotion.stamp_docs(ports, team, ORIG, "old") is None
    assert not shared_files.exists(team.dir / "docs-stamp-names.json")
    team.cfg["docs"] = {"enabled": True}
    take = [{"wo": "w", "hash": "h"}]
    for name, value in dict(unpromoted_stamp=None, out="base", collect_stamps=take, owe_stamps=None,
                            commit_stamp="stamp", settle_stamp=None, spawn=None).items():
        monkeypatch.setattr(promotion, name, Mock(return_value=value))
    wo = promotion.stamp_docs(ports, team, ORIG, "old")
    promotion.settle_stamp.assert_called_once_with(ports, team, [], take, "stamp")
    assert promotion.spawn.call_args.args[1].endswith(f" land {wo}")


def test_merge_body_uses_subjects_only(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    ports.child_env = dict
    git = Mock(side_effect=[SimpleNamespace(returncode=0, stdout="tree\n"), SimpleNamespace(stdout="commit\n")])
    monkeypatch.setattr(merge, "git", git)
    read = Mock(return_value="one\ntwo")
    monkeypatch.setattr(merge, "out", read)
    assert merge.merge_landing_member(team, "base", "old", {"wo": "w", "zone": "a"}, "tip", ports=ports) == ("commit", [])
    read.assert_called_once_with(ports, team.repo, "log", "--format=%s", "base..tip")
    message = git.call_args.args[-1]
    assert "one\ntwo" in message and not re.search("[0-9a-f]{7,}", message)


@pytest.mark.parametrize("reland", [True, False])
def test_revert_messages_use_work_order_names(shared_files, monkeypatch, reland):
    team, ports = review_case(shared_files)
    team.zones = {"a": ["a"]}
    ports.zone_coordinator = Mock(return_value="Coord-a")
    module = migrate if reland else commands
    git = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(module, "git", git)
    monkeypatch.setattr(module, "out", lambda p, repo, cmd, *args: f'Revert "w"\n\nThis reverts commit {ORIG}.' if cmd == "log" else "tip")

    def cut(p, t, zone, wo, **kwargs):
        t.save_wo({"wo": wo, "tree": "/tree"})

    monkeypatch.setattr(module, "wo_cut_git", cut)
    if reland:
        monkeypatch.setattr(migrate, "v2_layout", Mock(return_value=("exchange", "lane/", {}, [])))
        monkeypatch.setattr(migrate, "exchange_reverts", Mock(return_value=[(OTHER, "a", ORIG)]))
        with pytest.raises(SystemExit) as exc:
            migrate.cmd_migrate(ports, team, SimpleNamespace(step="reverts"))
        assert exc.value.code == 0
        expected = "as v2-reland-a-1."
    else:
        shared_files.write_text(team.dir / "landed.log", json.dumps({"wos": ["w"], "hash": ORIG, "zone": "a"}))
        monkeypatch.setattr(commands, "cmd_land", Mock())
        commands.cmd_revert(team, SimpleNamespace(wo="w"), ports=ports)
        expected = "This reverts w."
    message = git.call_args.args[-1]
    assert expected in message and ORIG not in message
    assert ("Made-By: ccdan land" in message) != reland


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
    assert all(part in notice.args[2] for part in (ORIG[:10], "/tree", "Finish it there", f"codeteam-land land {wo}"))

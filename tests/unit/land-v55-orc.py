"""Isolated v5.5 orc zone and legacy landing decisions."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_orc", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def records_team(records, *, v55=True):
    return SimpleNamespace(v55=v55,
                           wo_file=lambda name: SimpleNamespace(exists=lambda: name in records),
                           wo=lambda name: records[name])


def test_v55_zones_appends_orc_in_order():
    assert cl.v55_zones(SimpleNamespace(zones={"app": [], "web": []})) == ["app", "web", "orc"]


def test_v55_zones_does_not_duplicate_orc():
    assert cl.v55_zones(SimpleNamespace(zones={"app": [], "orc": [], "web": []})) == ["app", "orc", "web"]


def test_zone_coordinator_orc_default():
    team = SimpleNamespace(c=lambda key, default: default)
    assert cl.zone_coordinator(team, "orc") == "orc"


def test_zone_coordinator_orc_configured():
    team = SimpleNamespace(c=lambda key, default: {"orchestrator": "Orc-Custom"}.get(key, default))
    assert cl.zone_coordinator(team, "orc") == "Orc-Custom"


def test_zone_coordinator_app():
    team = SimpleNamespace(c=lambda key, default: "Orc-Custom")
    assert cl.zone_coordinator(team, "app") == "Coord-app"


def test_v54_orc_refusal_for_git_orc_record():
    team = records_team({"work": {"zone": "orc"}})
    assert cl.v54_orc_refusal(team, ["work"]) == (
        "work: under [land] v55 orc's work lands as zone orc, not by the git landing: "
        "wo-cut orc <name>, jj commit, join <name>, zit orc, squash orc, approve <change> <commit>, "
        "land-change <change>, land-verdict <change> pass|fail (SPEC v5.5 §2)"
    )


def test_v54_orc_refusal_disabled():
    team = records_team({"work": {"zone": "orc"}}, v55=False)
    assert cl.v54_orc_refusal(team, ["work"]) is None


def test_v54_orc_refusal_mock_is_not_true():
    team = records_team({"work": {"zone": "orc"}}, v55=Mock())
    assert cl.v54_orc_refusal(team, ["work"]) is None


def test_v54_orc_refusal_allows_codeteam_land():
    team = records_team({"work": {"zone": "orc", "made_by": "codeteam-land"}})
    assert cl.v54_orc_refusal(team, ["work"]) is None


def test_v54_orc_refusal_allows_migrated():
    team = records_team({"work": {"zone": "orc", "migrated": "v2 lane"}})
    assert cl.v54_orc_refusal(team, ["work"]) is None


def test_v54_orc_refusal_allows_workspace():
    team = records_team({"work": {"zone": "orc", "workspace": "request/work"}})
    assert cl.v54_orc_refusal(team, ["work"]) is None


def test_v54_orc_refusal_allows_app():
    team = records_team({"work": {"zone": "app"}})
    assert cl.v54_orc_refusal(team, ["work"]) is None


def test_v54_orc_refusal_names_first_offender():
    team = records_team({"app": {"zone": "app"}, "first": {"zone": "orc"}, "second": {"zone": "orc"}})
    assert cl.v54_orc_refusal(team, ["app", "first", "second"]) == (
        "first: under [land] v55 orc's work lands as zone orc, not by the git landing: "
        "wo-cut orc <name>, jj commit, join <name>, zit orc, squash orc, approve <change> <commit>, "
        "land-change <change>, land-verdict <change> pass|fail (SPEC v5.5 §2)"
    )


def test_v54_orc_refusal_skips_missing_file():
    team = records_team({"work": {"zone": "orc"}})
    assert cl.v54_orc_refusal(team, ["missing", "work"]) == (
        "work: under [land] v55 orc's work lands as zone orc, not by the git landing: "
        "wo-cut orc <name>, jj commit, join <name>, zit orc, squash orc, approve <change> <commit>, "
        "land-change <change>, land-verdict <change> pass|fail (SPEC v5.5 §2)"
    )


def test_orc_delivery_conflicted_landing():
    team = SimpleNamespace(integration="integration", notify=Mock(), c=lambda key, default: default)
    landing = SimpleNamespace(conflicts=["a.py"], resolved=[])
    with pytest.raises(SystemExit) as exc:
        cl.refuse_conflicted_landing(team, "fullchange", "orc", landing)
    assert exc.value.code == 2
    team.notify.assert_called_once_with(
        "orc", "REQUEST", "fullchange conflicted on integration: a.py; the squash comes back with the same change ID to resolve and squash again")


def test_orc_delivery_failed_landing(monkeypatch):
    team = SimpleNamespace(notify=Mock(), c=lambda key, default: default)
    monkeypatch.setattr(cl, "reset_landing", Mock(return_value="baseold"))
    cl.fail_landing(team, {"zone": "orc", "change_id": "fullchange"}, Path("folder"), ["a.py:3 boom"], Path("config"))
    team.notify.assert_called_once_with(
        "orc", "REQUEST", "fullchange failed: a.py:3 boom; it comes back to the zone with the same change ID to fix and squash again")


def test_orc_delivery_moved_zone_conflicts():
    team = SimpleNamespace(notify=Mock(), c=lambda key, default: default)
    move = SimpleNamespace(squash=None, conflicts={"c1": ["a.py"]}, squash_commit=None)
    cl.report_moved_zone(team, "zone/orc", move, "main", None)
    team.notify.assert_called_once_with("orc", "REQUEST", "zone/orc has conflicts after the move onto main: c1 a.py")


def test_orc_delivery_moved_zone_conflicts_configured():
    team = SimpleNamespace(notify=Mock(), c=lambda key, default: {"orchestrator": "Orc-X"}.get(key, default))
    move = SimpleNamespace(squash=None, conflicts={"c1": ["a.py"]}, squash_commit=None)
    cl.report_moved_zone(team, "zone/orc", move, "main", None)
    team.notify.assert_called_once_with("Orc-X", "REQUEST", "zone/orc has conflicts after the move onto main: c1 a.py")


def test_orc_git_checked_members_refuses(monkeypatch, capsys):
    team = records_team({"w": {"wo": "w", "zone": "orc", "tree": "t"}})
    team.c = lambda key, default: default
    team.save_wo = Mock()
    monkeypatch.setattr(cl, "entry_path", Mock(return_value=None))
    monkeypatch.setattr(cl, "check_work_order", Mock(return_value=["a.md"]))
    with pytest.raises(SystemExit) as exc:
        cl.checked_members(team, ["w"])
    assert exc.value.code == 5
    assert capsys.readouterr() == ("", "w: under [land] v55 orc's work lands as zone orc, not by the git landing: "
                                  "wo-cut orc <name>, jj commit, join <name>, zit orc, squash orc, approve <change> <commit>, "
                                  "land-change <change>, land-verdict <change> pass|fail (SPEC v5.5 §2)\n")


def test_orc_git_land_entry_sets_aside(monkeypatch, capsys):
    team = records_team({"w": {"wo": "w", "zone": "orc", "tree": "t"}})
    team.repo = Path("repo")
    team.landing = "landing"
    entry = Mock()
    entry.read_text.return_value = json.dumps({"wo": "w", "wos": ["w"], "review": "land"})
    monkeypatch.setattr(cl, "entry_current", Mock(return_value=True))
    monkeypatch.setattr(cl, "entry_members", Mock(return_value=[("w", "tip")]))
    aside = Mock()
    monkeypatch.setattr(cl, "set_aside_entry", aside)
    holders = Mock(return_value=[])
    monkeypatch.setattr(cl, "integration_holders", holders)
    monkeypatch.setattr(cl, "out", Mock(return_value="old"))
    monkeypatch.setattr(cl, "merge_chain", Mock(return_value=([("w", "new")], [], None)))
    monkeypatch.setattr(cl, "move_landing", Mock(return_value=False))
    assert cl.land_entry(team, entry) == 5
    aside.assert_called_once_with(team, entry)
    holders.assert_not_called()
    assert capsys.readouterr() == ("", "w: under [land] v55 orc's work lands as zone orc, not by the git landing: "
                                  "wo-cut orc <name>, jj commit, join <name>, zit orc, squash orc, approve <change> <commit>, "
                                  "land-change <change>, land-verdict <change> pass|fail (SPEC v5.5 §2)\n")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

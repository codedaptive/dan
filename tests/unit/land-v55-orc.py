"""Isolated v5.5 orc zone and legacy landing decisions, and each orc step's command run with faked collaborators."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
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
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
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
    cl.report_moved_zone(team, "zone/orc", move, "main", None, Path("cfg"))
    team.notify.assert_called_once_with("orc", "REQUEST", "zone/orc has conflicts after the move onto main: c1 a.py")


def test_orc_delivery_moved_zone_conflicts_configured():
    team = SimpleNamespace(notify=Mock(), c=lambda key, default: {"orchestrator": "Orc-X"}.get(key, default))
    move = SimpleNamespace(squash=None, conflicts={"c1": ["a.py"]}, squash_commit=None)
    cl.report_moved_zone(team, "zone/orc", move, "main", None, Path("cfg"))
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


class MemoryPath:
    def __init__(self, name, directories, files):
        self.path = Path(name)
        self.directories = directories
        self.files = files

    def __truediv__(self, child):
        return MemoryPath(self.path / child, self.directories, self.files)

    def __str__(self):
        return str(self.path)

    def __eq__(self, other):
        return isinstance(other, MemoryPath) and self.path == other.path

    @property
    def name(self):
        return self.path.name

    @property
    def parent(self):
        return MemoryPath(self.path.parent, self.directories, self.files)

    def is_dir(self):
        return str(self) in self.directories

    def is_file(self):
        return str(self) in self.files

    def exists(self):
        return self.is_file() or self.is_dir()

    def mkdir(self, **kwargs):
        pass

    def unlink(self, **kwargs):
        pass

    def read_text(self):
        return self.files[str(self)]

    def open(self, mode):
        return io.StringIO()

    def glob(self, pattern):
        return [MemoryPath(name, self.directories, self.files) for name in self.files
                if Path(name).parent == self.path and Path(name).match(pattern)]


@pytest.fixture
def orc_unit(monkeypatch):
    directories = {"team/zwt/app", "team/zwt/orc"}
    files = {}
    root = MemoryPath("team", directories, files)
    repo = MemoryPath("repo", directories, files)
    team = SimpleNamespace(v55=True, zones={"app": ["app"]}, m={"base": "main"}, integration="integration", cfg={}, manifest="team.toml",
                           c=lambda key, default: default, notify=Mock(), save_wo=Mock(), repo=repo, root=root,
                           dir=root / "land", wo_file=lambda wo: root / "land" / "wo" / f"{wo}.json")
    cfg = root / "land" / "config"
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    monkeypatch.setattr(cl, "Lock", lambda team: contextlib.nullcontext())
    monkeypatch.setattr(cl, "comment_only_squash", Mock(return_value=False))
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(side_effect=lambda *args, **kwargs: contextlib.nullcontext()))
    return SimpleNamespace(team=team, files=files, cfg=cfg)


def test_orc_step_wo_cut(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(return_value=[]), exclude=Mock()))
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(team.root / "zwt" / "orc", "zone/orc")))
    monkeypatch.setattr(cl, "root_links", Mock())
    monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
    monkeypatch.setattr(cl, "out", Mock(return_value="base"))
    add = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", add)
    cl.cmd_wo_cut(team, SimpleNamespace(zone="orc", wo="w", staff_as_orc=False, paths=None))
    assert capsys.readouterr() == ("team/wo/orc/w\n", "")
    add.assert_called_once_with(team.repo, team.root / "zwt" / "orc", team.root / "wo" / "orc" / "w",
                                "rwt-w", "zone/orc", ["."], config=cfg)
    rec = team.save_wo.call_args.args[0]
    assert {k: rec[k] for k in ("zone", "paths", "bookmark", "zone_folder")} == {
        "zone": "orc", "paths": ["."], "bookmark": "zone/orc", "zone_folder": "team/zwt/orc"}


def test_orc_step_join(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    rec = {"wo": "w", "zone": "orc", "tree": "team/wo/orc/w", "workspace": "rwt-w", "bookmark": "zone/orc", "paths": ["."]}
    team.wo = lambda wo: rec
    monkeypatch.setattr(cl, "uncommitted", Mock(return_value=""))
    monkeypatch.setattr(cl, "now", Mock(return_value="joined-time"))
    join = Mock(return_value=SimpleNamespace(status="joined", conflicts={}))
    monkeypatch.setattr(cl.codeteam_jj, "join", join)
    cl.cmd_join(team, SimpleNamespace(wo="w"))
    assert capsys.readouterr() == ("joined w: zone/orc\n", "")
    join.assert_called_once_with(team.repo, "team/wo/orc/w", "@-", "zone/orc", config=cfg)
    assert team.save_wo.call_args.args[0]["joined"] == "joined-time"


def test_orc_step_zit(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    rec = {"wo": "w", "zone": "orc", "tree": "team/wo/orc/w", "workspace": "rwt-w", "joined": "earlier"}
    orc_unit.files["team/land/wo/w.json"] = json.dumps(rec)
    monkeypatch.setattr(cl, "uncommitted", Mock(return_value=""))
    retire = Mock()
    monkeypatch.setattr(cl, "retire_request", retire)
    put = Mock()
    remove = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock(return_value=()), raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "put_folder_on", put)
    monkeypatch.setattr(cl.codeteam_jj, "remove_folder", remove)
    cl.cmd_zit(team, SimpleNamespace(zone="orc"))
    assert capsys.readouterr() == ("zit orc: no zone integration tests\nzit orc: PASS\n", "")
    put.assert_called_once_with(team.root / "zwt" / "orc", "zone/orc", config=cfg)
    remove.assert_called_once_with(team.repo, "rwt-w", config=cfg)
    retire.assert_called_once_with(team, rec, "zit")


def test_orc_step_squash(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    squash = Mock(return_value=SimpleNamespace(change_id="chg", commit_id="cmt", conflicted=False))
    monkeypatch.setattr(cl.codeteam_jj, "squash", squash)
    cl.cmd_squash(team, SimpleNamespace(zone="orc", message=None))
    assert capsys.readouterr() == ("squash chg cmt\n", "")
    assert squash.call_args.args == (team.repo, team.root / "zwt" / "orc", "main", "zone/orc", "squash zone/orc")
    assert squash.call_args.kwargs["config"] == cfg
    assert callable(squash.call_args.kwargs["lock"])


def orc_squash(team, monkeypatch, capsys):
    """Squash zone/orc out of zwt/orc and return the change and commit it prints, for the steps that take a change."""
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "squash", Mock(return_value=SimpleNamespace(change_id="chg", commit_id="cmt",
                                                                                     conflicted=False)))
    cl.cmd_squash(team, SimpleNamespace(zone="orc", message=None))
    verb, change, commit = capsys.readouterr().out.split()
    assert verb == "squash"
    return change, commit


def test_orc_step_show(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    change, _ = orc_squash(team, monkeypatch, capsys)
    show = Mock(return_value="diff line\n")
    monkeypatch.setattr(cl.codeteam_jj, "show", show)
    cl.cmd_show(team, SimpleNamespace(change=change, since_approval=False))
    assert capsys.readouterr() == ("diff line\n", "")
    show.assert_called_once_with(team.repo, "chg", config=cfg, approved=None)


def test_orc_step_approve(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    change, commit = orc_squash(team, monkeypatch, capsys)
    resolve = Mock(return_value=("chg", "cmt"))
    monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", resolve)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value=None))
    save = Mock()
    monkeypatch.setattr(cl, "save_approval", save)
    cl.cmd_approve(team, SimpleNamespace(change=change, commit=commit))
    assert capsys.readouterr() == ("approved chg cmt\n", "")
    resolve.assert_called_once_with(team.repo, "chg", config=cfg)
    save.assert_called_once_with(team, "chg", "cmt", "review", None)


def test_orc_step_land_change(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    monkeypatch.setattr(cl, "positions_hold", Mock(return_value=False))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "baseold"}))
    monkeypatch.setattr(cl, "check_landing_approval", Mock())
    monkeypatch.setattr(cl, "integration_folder", Mock(return_value=team.root / "jj-integration"))
    monkeypatch.setattr(cl, "landing_list", Mock(return_value=[]))
    monkeypatch.setattr(cl, "g7_commands", Mock(return_value=[]), raising=False)
    saved = Mock()
    monkeypatch.setattr(cl, "save_record", saved)
    monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", Mock(return_value=("fullchange", "commit")))
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(side_effect=lambda repo, folder, base, key, **kwargs: "fullchange" if key == "zone/orc" else None))
    land = Mock(return_value=SimpleNamespace(landed=True, position="merge1", resolved=[], conflicts=[]))
    monkeypatch.setattr(cl.codeteam_jj, "land", land)
    cl.cmd_land_change(team, SimpleNamespace(change="fullchange"))
    assert capsys.readouterr() == ("landed fullchange on integration at merge1\n", "")
    assert saved.call_args.args[1]["zone"] == "orc"
    land.assert_called_once_with(team.repo, team.root / "jj-integration", "integration", "fullchange", "land fullchange (zone/orc)", config=cfg)


def test_orc_step_verdict_pass(orc_unit, monkeypatch, capsys):
    monkeypatch.setattr(cl, "reach", Mock(return_value=[]))
    team, cfg = orc_unit.team, orc_unit.cfg
    orc_unit.files["team/land/v55-landing.json"] = json.dumps({"change_id": "fullchange", "zone": "orc", "base": "baseold", "changed": []})
    monkeypatch.setattr(cl, "integration_folder", Mock(return_value=team.root / "jj-integration"))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "baseold"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    publish = Mock(return_value="target1")
    monkeypatch.setattr(cl.codeteam_jj, "publish", publish)
    moves = Mock(return_value={"zone/app": cl.codeteam_jj.ZoneMove("moved", {}, None, None, None),
                               "zone/orc": cl.codeteam_jj.ZoneMove("moved", {}, None, None, None)})
    monkeypatch.setattr(cl.codeteam_jj, "move_zones", moves)
    cl.cmd_land_verdict(team, SimpleNamespace(change="fullchange", verdict="pass", failure=[]))
    assert capsys.readouterr() == ("published fullchange to main at target1\nzone/app: moved\nzone/orc: moved\n", "")
    publish.assert_called_once_with(team.root / "jj-integration", "main", "integration", "baseold", config=cfg)
    moves.assert_called_once_with(team.repo, "main", {"zone/app": team.root / "zwt" / "app", "zone/orc": team.root / "zwt" / "orc"}, config=cfg, approved={})


def test_orc_step_verdict_fail(orc_unit, monkeypatch, capsys):
    team, cfg = orc_unit.team, orc_unit.cfg
    orc_unit.files["team/land/v55-landing.json"] = json.dumps({"change_id": "fullchange", "zone": "orc", "base": "baseold"})
    monkeypatch.setattr(cl, "integration_folder", Mock(return_value=team.root / "jj-integration"))
    monkeypatch.setattr(cl, "record_positions", Mock())
    reset = Mock(return_value="resetcommit")
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", reset)
    cl.cmd_land_verdict(team, SimpleNamespace(change="fullchange", verdict="fail", failure=["a.py:3 boom"]))
    assert capsys.readouterr() == ("failed fullchange: integration back on resetcommit; back to zone/orc\n", "")
    reset.assert_called_once_with(team.root / "jj-integration", "integration", "baseold", config=cfg)
    team.notify.assert_called_once_with("orc", "REQUEST", "fullchange failed: a.py:3 boom; it comes back to the zone with the same change ID to fix and squash again")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

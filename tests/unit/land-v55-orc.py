"""Isolated v5.5 orc zone and legacy landing decisions, and each orc step's command run with faked collaborators."""
import contextlib
import importlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, Mock, call

import pytest

no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = pytest.mark.usefixtures("no_seat")

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_orc", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
ORC_REFUSAL = ("[land] v55", "not by the git landing", 'wo-cut orc <name> --goal "<goal>" --done "<done>"',
               "ccwuji save", "join <name>", "zit orc", "squash orc", "approve <change> <commit>",
               "land-change <change>", "land-verdict <change> pass|fail", "(SPEC v5.5 §2)", "Builder-X")


def records_team(records, *, v55=True):
    return SimpleNamespace(v55=v55, m={"assistants": [{"name": "Builder-X", "agent": "integration-builder"}]},
                           c=lambda key, default: default,
                           wo_file=lambda name: SimpleNamespace(exists=lambda: name in records),
                           wo=lambda name: records[name])


@pytest.mark.parametrize("zones, expected", [
    pytest.param({"app": [], "web": []}, ["app", "web", "orc"], id="appends-orc"),
    pytest.param({"app": [], "orc": [], "web": []}, ["app", "orc", "web"], id="no-duplicate"),
])
def test_v55_zones(zones, expected):
    assert cl.v55_zones(SimpleNamespace(zones=zones)) == expected


@pytest.mark.parametrize("settings, zone, expected", [
    pytest.param({}, "orc", "orc", id="orc-default"),
    pytest.param({"orchestrator": "Orc-Custom"}, "orc", "Orc-Custom", id="orc-configured"),
    pytest.param({"orchestrator": "Orc-Custom"}, "app", "Coord-app", id="app"),
])
def test_zone_coordinator_orc(settings, zone, expected):
    team = SimpleNamespace(c=lambda key, default: settings.get(key, default))
    assert cl.zone_coordinator(team, zone) == expected


@pytest.mark.parametrize("records, members, offender, assistants, integrator", [
    pytest.param({"app": {"zone": "app"}, "first": {"zone": "orc"}, "second": {"zone": "orc"}},
                 ["app", "first", "second"], "first", [{"agent": "integration-builder", "name": "Builder-X"}],
                 "Builder-X", id="configured-integrator"),
    pytest.param({"work": {"zone": "orc"}}, ["missing", "work"], "work", [], "the integrator", id="no-integrator"),
])
def test_v54_orc_refusal_tokens(records, members, offender, assistants, integrator):
    team = records_team(records)
    team.m["assistants"] = assistants
    text = cl.v54_orc_refusal(team, members)
    assert text.startswith(f"{offender}:")
    for token in (*ORC_REFUSAL[:-1], integrator):
        assert token in text
    if offender == "first":
        assert "second" not in text


@pytest.mark.parametrize("record, v55", [
    pytest.param({"zone": "orc"}, False, id="disabled"),
    pytest.param({"zone": "orc"}, Mock(), id="mock-is-not-true"),
    pytest.param({"zone": "orc", "made_by": "codeteam-land"}, True, id="codeteam-land"),
    pytest.param({"zone": "orc", "migrated": "v2 lane"}, True, id="migrated"),
    pytest.param({"zone": "orc", "workspace": "request/work"}, True, id="workspace"),
    pytest.param({"zone": "app"}, True, id="app"),
])
def test_v54_orc_refusal_allows(record, v55):
    team = records_team({"work": record}, v55=v55)
    assert cl.v54_orc_refusal(team, ["work"]) is None


def test_orc_delivery_conflicted_landing():
    team = SimpleNamespace(integration="integration", notify=Mock(), c=lambda key, default: default)
    landing = SimpleNamespace(conflicts=["a.py"], resolved=[])
    with pytest.raises(SystemExit) as exc:
        cl.refuse_conflicted_landing(team, "fullchange", "orc", landing)
    assert exc.value.code == 2
    team.notify.assert_called_once_with(
        "orc", "REQUEST", "fullchange conflicted on integration: a.py; the squash comes back with the same change ID to resolve and squash again")


@pytest.mark.parametrize("settings, coordinator", [({}, "orc"), ({"orchestrator": "Orc-X"}, "Orc-X")],
                         ids=["default", "configured"])
def test_orc_delivery_refused_zone_conflicts(monkeypatch, tmp_path, settings, coordinator):
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, notify=Mock(), c=lambda key, default: settings.get(key, default),
                           repo=Path("repo"))
    move = SimpleNamespace(status="conflicted", squash=None, conflicts={"c1": ["a.py"]}, squash_commit=None)
    cl.report_moved_zone(team, "zone/orc", move, "main", None, None)
    team.notify.assert_called_once_with(coordinator, "REQUEST", "zone/orc not moved: conflicts to resolve in c1: a.py; it moves onto main at the next pass once none is left")


def test_orc_git_checked_members_refuses(monkeypatch, capsys):
    team = records_team({"w": {"wo": "w", "zone": "orc", "tree": "t"}})
    team.c = lambda key, default: default
    team.save_wo = Mock()
    monkeypatch.setattr(cl, "entry_path", Mock(return_value=None))
    monkeypatch.setattr(cl, "check_work_order", Mock(return_value=["a.md"]))
    with pytest.raises(SystemExit) as exc:
        cl.checked_members(team, ["w"])
    assert exc.value.code == 5
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.startswith("w:") and len(output.err.splitlines()) == 1
    for token in ORC_REFUSAL:
        assert token in output.err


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
    aside.assert_called_once()
    assert aside.call_args.args[:2] == (team, entry)
    assert all(token in aside.call_args.args[2] for token in ORC_REFUSAL)
    holders.assert_not_called()
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.startswith("w:") and len(output.err.splitlines()) == 1
    for token in ORC_REFUSAL:
        assert token in output.err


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

    def with_name(self, name):
        return MemoryPath(self.path.with_name(name), self.directories, self.files)

    def is_dir(self):
        return str(self) in self.directories

    def is_file(self):
        return str(self) in self.files

    def exists(self):
        return self.is_file() or self.is_dir()

    def mkdir(self, **kwargs):
        pass

    def unlink(self, missing_ok=False):
        if self.files.pop(str(self), None) is None and not missing_ok:
            raise FileNotFoundError(str(self))

    def read_text(self):
        if str(self) not in self.files:
            raise FileNotFoundError(str(self))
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
    monkeypatch.setattr(cl, "Lock", lambda team: contextlib.nullcontext())
    monkeypatch.setattr(cl, "FindingsLock", lambda team: contextlib.nullcontext())
    monkeypatch.setattr(cl, "file_lock", lambda path: contextlib.nullcontext())
    monkeypatch.setattr(cl, "comment_only_squash", Mock(return_value=False))
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())
    monkeypatch.setattr(cl, "zone_at_base", Mock(return_value=False))  # repo is a MemoryPath: no git to read
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(side_effect=lambda *args, **kwargs: contextlib.nullcontext()))
    return SimpleNamespace(team=team, files=files)


@pytest.mark.parametrize("goal, done, missing", [
    pytest.param(None, "d", "--goal", id="missing-goal"),
    pytest.param("g", None, "--done", id="missing-done"),
    pytest.param("", "d", "--goal", id="empty-goal"),
    pytest.param("g", "", "--done", id="empty-done"),
    pytest.param("  ", "d", "--goal", id="blank-goal"),
    pytest.param("g", "  ", "--done", id="blank-done"),
])
def test_cut_goal_done_refusals(goal, done, missing, tmp_path, capsys):
    class Team:
        v55 = True
        zones = {"app": ["app"]}
        m = {}
        root = tmp_path
        dir = tmp_path / "land"

        def c(self, key, default):
            return default

        def wo_file(self, wo):
            return self.dir / "wo" / f"{wo}.json"

        @property
        def repo(self):
            pytest.fail("cut accessed repository before refusing missing metadata")

    team = Team()
    args = SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False,
                           with_=None, goal=goal, done=done)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_wo_cut(team, args)
    assert exc.value.code != 0
    assert missing in capsys.readouterr().err
    assert not (team.root / "wo" / "app" / "w").exists()
    assert not team.wo_file("w").exists()


def test_orc_step_wo_cut(orc_unit, monkeypatch, capsys):
    team = orc_unit.team
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(return_value=[]), exclude=Mock()))
    monkeypatch.setattr(cl, "ensure_ccwuji_repo", Mock())
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(team.root / "zwt" / "orc", "zone/orc")))
    monkeypatch.setattr(cl, "root_links", Mock())
    monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
    monkeypatch.setattr(cl, "out", Mock(return_value="base"))
    add = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", add)
    cl.cmd_wo_cut(team, SimpleNamespace(zone="orc", wo="w", staff_as_orc=False, paths=None, goal="g", done="d"))
    assert capsys.readouterr() == ("team/wo/orc/w\n", "")
    assert add.call_count == 1
    assert add.call_args.args == (team.repo, team.root / "zwt" / "orc", team.root / "wo" / "orc" / "w",
                                  "rwt-w", "zone/orc", ["."])
    assert add.call_args.kwargs["wait"] is False
    rec = team.save_wo.call_args.args[0]
    assert {k: rec[k] for k in ("zone", "paths", "bookmark", "zone_folder")} == {
        "zone": "orc", "paths": ["."], "bookmark": "zone/orc", "zone_folder": "team/zwt/orc"}


def test_orc_step_zit(orc_unit, monkeypatch, capsys):
    team = orc_unit.team
    rec = {"wo": "w", "zone": "orc", "tree": "team/wo/orc/w", "workspace": "rwt-w", "joined": "earlier"}
    orc_unit.files["team/land/wo/w.json"] = json.dumps(rec)
    monkeypatch.setattr(cl, "uncommitted", Mock(return_value=""))
    retire = Mock()
    monkeypatch.setattr(cl, "retire_request", retire)
    refresh = Mock(return_value=())
    remove = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", refresh, raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "remove_folder", remove)
    # With no step, G4 lists the tested tree for orc's test files; this orc holds none.
    monkeypatch.setattr(cl.codeteam_jj, "file_list", Mock(return_value=[]))
    monkeypatch.setattr(cl.codeteam_jj, "_git", Mock(return_value=SimpleNamespace(stdout="tip\n")))
    monkeypatch.setattr(cl, "standing_zit_pass", Mock(return_value=None))
    monkeypatch.setattr(team, "log", Mock(), raising=False)
    cl.cmd_zit(team, SimpleNamespace(zone="orc", fresh=False))
    assert capsys.readouterr() == ("zit orc: no zone integration tests\nzit orc: PASS\n", "")
    refresh.assert_called_once_with(team.root / "zwt" / "orc", ["."], wait=False)
    remove.assert_called_once_with(team.repo, "rwt-w")
    retire.assert_called_once_with(team, rec, "zit")


def test_orc_step_squash(orc_unit, monkeypatch, capsys):
    team = orc_unit.team
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "_git", Mock(return_value=SimpleNamespace(stdout="")))
    monkeypatch.setattr(cl.codeteam_jj, "file_list", Mock(return_value=[]))
    squash = Mock(return_value=SimpleNamespace(change_id="chg", commit_id="cmt", conflicted=False))
    monkeypatch.setattr(cl.codeteam_jj, "squash", squash)
    cl.cmd_squash(team, SimpleNamespace(zone="orc", message=None))
    assert capsys.readouterr() == ("squash chg cmt\n", "")
    assert squash.call_args.args == (team.repo, team.root / "zwt" / "orc", "main", "zone/orc", "squash zone/orc")
    assert callable(squash.call_args.kwargs["lock"])


def orc_squash(team, monkeypatch, capsys):
    """Squash zone/orc out of zwt/orc and return the change and commit it prints, for the steps that take a change."""
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "_git", Mock(return_value=SimpleNamespace(stdout="")))
    monkeypatch.setattr(cl.codeteam_jj, "file_list", Mock(return_value=[]))
    monkeypatch.setattr(cl.codeteam_jj, "squash", Mock(return_value=SimpleNamespace(change_id="chg", commit_id="cmt",
                                                                                     conflicted=False)))
    cl.cmd_squash(team, SimpleNamespace(zone="orc", message=None))
    verb, change, commit = capsys.readouterr().out.split()
    assert verb == "squash"
    return change, commit


def test_orc_step_approve(orc_unit, monkeypatch, capsys):
    team = orc_unit.team
    change, commit = orc_squash(team, monkeypatch, capsys)
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(side_effect=lambda repo, folder, base, key, **kwargs: "chg" if key == "zone/orc" else None))
    resolve = Mock(return_value=("chg", "cmt"))
    monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", resolve)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value=None))
    monkeypatch.setattr(cl, "crosses_zones", Mock(return_value=False))
    save = Mock()
    monkeypatch.setattr(cl, "save_approval", save)
    cl.cmd_approve(team, SimpleNamespace(change=change, commit=commit))
    assert capsys.readouterr() == ("approved chg cmt\n", "")
    # The change given, then zone/orc's squash out, to find the zone at its commit.
    assert resolve.call_args_list == [call(team.repo, "chg")] * 2
    cl.approved_commit.assert_called_once_with(team, "orc", "cmt")
    save.assert_called_once_with(team, "orc", "cmt", "review", None)


def test_orc_step_land_change(orc_unit, monkeypatch, capsys):
    team = orc_unit.team
    monkeypatch.setattr(cl, "positions_hold", Mock(return_value=False))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "baseold"}))
    monkeypatch.setattr(cl, "check_landing_approval", Mock())
    monkeypatch.setattr(cl, "integration_folder", Mock(return_value=team.root / "jj-integration"))
    monkeypatch.setattr(cl, "clean_integration_folder", Mock())
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(stdout="INTEGRATION\n")))
    monkeypatch.setattr(cl, "landing_list", Mock(return_value=[]))
    monkeypatch.setattr(cl, "g7_commands", Mock(return_value=[]), raising=False)
    saved = Mock()
    monkeypatch.setattr(cl, "save_record", saved)
    monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", Mock(return_value=("fullchange", "commit")))
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(side_effect=lambda repo, folder, base, key, **kwargs: "fullchange" if key == "zone/orc" else None))
    land = Mock(return_value=SimpleNamespace(landed=True, position="merge1", resolved=[], conflicts=[]))
    monkeypatch.setattr(cl.codeteam_jj, "land", land)
    monkeypatch.setattr(cl, "add_evidence", Mock())
    cl.cmd_land_change(team, SimpleNamespace(change="fullchange"))
    assert capsys.readouterr() == ("landed fullchange on integration at merge1\n", "")
    assert saved.call_args.args[1]["zone"] == "orc"
    land.assert_called_once_with(team.repo, team.root / "jj-integration", "integration", "commit", "land fullchange (zone/orc)")


def test_orc_step_verdict_pass(orc_unit, monkeypatch, capsys):
    monkeypatch.setattr(cl, "reach", Mock(return_value=[]))
    team = orc_unit.team
    orc_unit.files["team/land/v55-landing.json"] = json.dumps({"change_id": "fullchange", "commit": "commit1", "zone": "orc", "position": "M1", "base": "baseold", "changed": []})
    monkeypatch.setattr(cl, "integration_folder", Mock(return_value=team.root / "jj-integration"))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "baseold"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    publish = Mock(return_value="target1")
    monkeypatch.setattr(cl.codeteam_jj, "publish", publish)
    moves = Mock(return_value={"zone/app": cl.codeteam_jj.ZoneMove("moved", {}, None, None, None),
                               "zone/orc": cl.codeteam_jj.ZoneMove("moved", {}, None, None, None)})
    monkeypatch.setattr(cl.codeteam_jj, "move_zones", moves)
    monkeypatch.setattr(cl, "move_live_checkout", Mock())
    monkeypatch.setattr(cl, "wuji_published", Mock(return_value=None))
    monkeypatch.setattr(cl, "record_publish_evidence", Mock())
    monkeypatch.setattr(cl, "queue_docs_job", Mock())
    monkeypatch.setattr(cl, "save_record", lambda path, rec: orc_unit.files.__setitem__(str(path), json.dumps(rec)))
    cl.cmd_land_verdict(team, SimpleNamespace(change="fullchange", verdict="pass", failure=[]))
    assert capsys.readouterr() == ("published fullchange to main at target1\nzone/app: moved\nzone/orc: moved\n", "")
    publish.assert_called_once_with(team.root / "jj-integration", "main", "integration", "baseold")
    moves.assert_called_once_with(team.repo, "main", {"zone/app": team.root / "zwt" / "app", "zone/orc": team.root / "zwt" / "orc"}, approved={},
                                  published="zone/orc", try_lock=ANY)


def test_orc_step_verdict_fail(orc_unit, monkeypatch, capsys):
    team = orc_unit.team
    team.c = lambda key, default: "Orc-Codeteam-jj" if key == "orchestrator" else default
    orc_unit.files["team/land/v55-landing.json"] = json.dumps({"change_id": "fullchange", "commit": "commit1", "zone": "orc", "base": "baseold", "changed": ["a.py"], "g7_failures": [{"step": "s", "check": None, "tests": []}]})
    monkeypatch.setattr(cl, "squash_hunks", Mock(return_value={"a.py": [(3, 3)]}), raising=False)
    monkeypatch.setattr(cl.os.path, "lexists", lambda path: False)
    monkeypatch.setattr(cl, "integration_folder", Mock(return_value=team.root / "jj-integration"))
    monkeypatch.setattr(cl, "record_positions", Mock())
    reset = Mock(return_value="resetcommit")
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", reset)
    cl.cmd_land_verdict(team, SimpleNamespace(change="fullchange", verdict="fail", failure=["a.py:3 boom"]))
    output = capsys.readouterr()
    assert output.out.splitlines() == [
        "no CodeGraph index in team/jj-integration: matched on the failure's stack frames alone",
        "failed fullchange: integration back on resetcommit; back to zone/orc",
    ]
    assert not output.err
    reset.assert_called_once_with(team.root / "jj-integration", "integration", "baseold")
    team.notify.assert_called_once_with("Orc-Codeteam-jj", "REQUEST", "fullchange failed: a.py:3 boom; it comes back to the zone with the same change ID to fix and squash again")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

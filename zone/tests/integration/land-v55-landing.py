"""The opt-in v5.5 landing and publication contract."""
import fcntl
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-v55-landing-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
# The core-to-land_v55 command interface uses a fake jj transport, not a real jj repo.
(SEED_REPO / ".jj").mkdir(parents=True)


environment = partial(setup.environment, SSH_AUTH_SOCK="/tmp/test-agent.sock")


cl = setup.load_entry("cl_v55_landing", run=None, env=environment(Path(SEED.name) / "load-home"), clear=True, register=True)
# g7_commands' guide line for failures naming no place, printed after every step list.
PLACELESS = cl.g7_commands.__globals__["_PLACELESS_GUIDE"]
import codeteam_jj as jj


@pytest.fixture
def landing(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        manifest = root / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                            '[land]\nv55 = true\nseed_index = false\n'
                            '[[lanes]]\nname = "app"\npath = "app"\n'
                            '[[lanes]]\nname = "web"\npath = "web"\n')
        with patch.dict(os.environ, environment(home), clear=True):
            team = cl.Team(manifest)
            team.notify = Mock()
            for folder in (team.root / "jj-integration", team.root / "zwt" / "app", team.root / "zwt" / "web"):
                folder.mkdir(parents=True)
            calls, answers, configs = [], {}, []

            def fake(argv, *, cwd, env, capture_output, text, stdin):
                args = tuple(argv[3:])
                calls.append((args, cwd))
                configs.append((args, env.get("JJ_CONFIG")))
                return SimpleNamespace(returncode=0, stdout="jj 0.47.1\n" if args == ("--version",) else answers.get(args, ""), stderr="")

            monkeypatch.setattr(jj, "subprocess", SimpleNamespace(run=fake, DEVNULL=subprocess.DEVNULL))
            monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(stdout="", stderr="", returncode=0)))
            monkeypatch.setattr(cl, "out", Mock(return_value="web/view.py\napp/a.py\n"))
            monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
            monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[("tests app (app)", "make zone-test-one DIR=app")]))
            monkeypatch.setattr(cl, "current_positions", lambda team: {"refs/heads/main": "baseold", "refs/heads/integration": "baseold"})
            monkeypatch.setattr(cl, "spawn", Mock())
            monkeypatch.setattr(cl, "Team", lambda *args, **kwargs: team)
            answers[("log", "--no-graph", "-r", "X", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"')] = "fullchange currentcommit\n"
            answers[("log", "--no-graph", "-r", "fullchange", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"')] = "fullchange currentcommit\n"
            (team.dir / "v55-positions.json").write_text(json.dumps({"refs": {"refs/heads/main": "baseold", "refs/heads/integration": "baseold"}}))
            yield SimpleNamespace(team=team, manifest=manifest, calls=calls, answers=answers, configs=configs)


def invoke(ctx, *args):
    try:
        result = cl.main([str(ctx.manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


def approve(ctx, commit="currentcommit", change="fullchange"):
    path = ctx.team.dir / "approvals" / f"{change}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"change_id": change, "commit_id": commit, "approved": "earlier", "how": "review", "previous": None}))
    return path


def approve_zone(ctx, commit="currentcommit", zone="app", approved="2026-11-23T10:00:00+00:00"):
    """A zone's approval as approve writes it: approvals/<commit>.json under the zone."""
    path = ctx.team.dir / "approvals" / f"{commit}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"commit_id": commit, "zone": zone, "approved": approved, "how": "review", "previous": None}))
    return path


def place_read(change):
    # The one jj log that squash_out makes to place a squash's commits against main.
    return ("log", "--no-graph", "-r", f"change_id({change})", "-T",
            'commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
            'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')


def squash(ctx, zone="app", change="fullchange", commit="currentcommit"):
    (ctx.team.repo / ".jj" / f"codeteam-squash-zone%2F{zone}").write_text(change + "\n")
    ctx.answers[place_read(change)] = f"{commit} current\n"


def pending(ctx, changed=None):
    path = ctx.team.dir / "v55-landing.json"
    path.write_text(json.dumps({"change_id": "fullchange", "commit": "currentcommit", "zone": "app", "position": "mergecommit", "base": "baseold", "changed": changed if changed is not None else ["web/view.py", "app/a.py"], "time": "earlier"}))
    return path


def refs(ctx):
    return json.loads((ctx.team.dir / "v55-positions.json").read_text())["refs"]


def reset_answers(ctx, monkeypatch):
    # reset_onto reads origin's current commit first; the fixture's word IDs are no real commit IDs, which
    # current_commit refuses, so each is its change's current one.
    monkeypatch.setattr(jj, "current_commit", lambda tree, commit, **kwargs: ("change", commit))
    ctx.answers[("log", "--no-graph", "-r", "integration & merges() ~ ::baseold", "-T", 'change_id ++ "\\n"')] = "mergestale\n"
    ctx.answers[("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')] = "resetcommit\n"


def publish_fake(monkeypatch, result="targetcommit"):
    return monkeypatch.setattr(jj, "publish", Mock(return_value=result))


@pytest.mark.parametrize("command", [("land-change", "X"), ("land-verdict", "X", "pass")])
def test_switch_off_new_commands_refuse_without_writes(landing, capsys, command):
    landing.team.v55 = False
    before = {p.relative_to(landing.team.dir) for p in landing.team.dir.rglob("*")}
    assert invoke(landing, *command) == 5
    assert capsys.readouterr() == ("", f"{command[0]} needs [land] v55\n")
    assert landing.calls == []
    assert {p.relative_to(landing.team.dir) for p in landing.team.dir.rglob("*")} == before


def test_guard_stops_before_any_jj_move(landing, monkeypatch, capsys):
    monkeypatch.setattr(cl, "positions_hold", lambda team: True)
    assert invoke(landing, "land-change", "X") == 5
    assert capsys.readouterr() == ("", "land-change X: the v55 guard holds landings: integration or base is off its recorded position\n")
    assert landing.calls == []


def test_existing_landing_refuses_another(landing, capsys):
    pending(landing)
    assert invoke(landing, "land-change", "X") == 5
    assert capsys.readouterr() == ("", "land-change X: fullchange is landed and waits for its verdict: land-verdict fullchange pass|fail\n")
    assert landing.calls == []


def test_withdraw_during_landing_removes_member_before_publish(landing, monkeypatch):
    squash(landing)
    approval = approve_zone(landing)
    def withdraw(*args, keep, **kwargs):
        keep("currentcommit")  # as codeteam_jj.withdraw does before any write: the withdrawal is recorded there
        return jj.Squash("fullchange", "currentcommit", False)

    monkeypatch.setattr(jj, "withdraw", withdraw)
    monkeypatch.setattr(cl, "commit_on_base", lambda *args: False)  # the fixture's git answers 0 to every ancestry ask
    monkeypatch.setattr(jj, "reset_integration", lambda *args, **kwargs: "baseold")
    # The fixture's word IDs are no real commit IDs, which current_commit refuses: each is its change's current one.
    monkeypatch.setattr(jj, "current_commit", lambda tree, commit, **kwargs: ("change", commit))
    published = Mock(return_value="publishedcommit")
    monkeypatch.setattr(jj, "publish", published)
    result = []
    thread = threading.Thread(target=lambda: result.append(invoke(landing, "squash-withdraw", "app", "--reason", "revise")))
    with (landing.team.dir / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            thread.start()
            thread.join(60)
            assert not thread.is_alive(), "withdraw waited for the landing lock"
            assert result == [0]
            assert not approval.exists()
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            thread.join(60)
    pending(landing)
    assert invoke(landing, "land-verdict", "fullchange", "pass") == 3
    assert not published.called
    assert refs(landing)["refs/heads/main"] == "baseold"


def test_folderless_approved_squash_queues(landing):
    squash(landing)
    approve_zone(landing)
    (landing.team.root / "zwt" / "app").rmdir()
    assert cl.batch_queue(landing.team, cl.jj_config(landing.team)) == {"fullchange": "app"}


def test_missing_approval_refuses(landing, capsys):
    squash(landing)
    assert invoke(landing, "land-change", "X") == 5
    assert capsys.readouterr() == ("", "land-change X: no approval recorded\n")


def test_unchanged_approval_is_rerecorded(landing, monkeypatch, capsys):
    old = approve_zone(landing, "oldcommit")
    squash(landing)
    monkeypatch.setattr(jj, "land", Mock(return_value=jj.Landing(True, "mergecommit", (), ())))
    assert invoke(landing, "land-change", "X") == 0
    assert capsys.readouterr().out.splitlines()[0] == "re-recorded fullchange currentcommit (no change since oldcommit)"
    record = json.loads((landing.team.dir / "approvals" / "currentcommit.json").read_text())
    assert (record["commit_id"], record["zone"], record["how"], record["previous"]) == ("currentcommit", "app", "re-record", "oldcommit")
    assert not old.exists()


def test_changed_approval_refuses(landing, capsys):
    squash(landing)
    approve_zone(landing, "oldcommit")
    landing.answers[("interdiff", "--from", "oldcommit", "--to", "currentcommit")] = "changed\n"
    assert invoke(landing, "land-change", "X") == 3
    assert capsys.readouterr() == ("", "land-change X: changed since its approval at oldcommit; Kong reviews it again\n")


def test_missing_zone_squash_refuses(landing, capsys):
    approve(landing)
    assert invoke(landing, "land-change", "X") == 5
    assert capsys.readouterr() == ("", "land-change X: no zone's squash out is at currentcommit\n")


@pytest.mark.parametrize("union, union_line", [((), ""), (("DECISIONS.md", "x.md"), "union-resolved: DECISIONS.md, x.md\n")],
                         ids=["clean", "union-resolved-listed"])
def test_clean_landing_records_position_and_changed_files(landing, monkeypatch, capsys, union, union_line):
    approve(landing)
    squash(landing)
    land = Mock(return_value=jj.Landing(True, "mergecommit", (), union))
    monkeypatch.setattr(jj, "land", land)
    assert invoke(landing, "land-change", "X") == 0
    folder = landing.team.root / "jj-integration"
    assert capsys.readouterr() == (f"landed fullchange on integration at mergecommit\n{union_line}no CodeGraph index in {folder}: changed files listed instead\n  web/view.py\n  app/a.py\nG7: run these commands in {folder}, and only these:\n--- G7 step 1 of 1: tests app (app) ---\n( export GROUP=integration CODETEAM_TEST_GROUP=integration; make zone-test-one DIR=app\n)\n--- end of G7 step 1 ---\n{PLACELESS}\n", "")
    assert refs(landing) == {"refs/heads/main": "baseold", "refs/heads/integration": "mergecommit"}
    record = json.loads((landing.team.dir / "v55-landing.json").read_text())
    assert {k: record[k] for k in ("change_id", "commit", "zone", "position", "base", "changed")} == {"change_id": "fullchange", "commit": "currentcommit", "zone": "app", "position": "mergecommit", "base": "baseold", "changed": ["web/view.py", "app/a.py"]}
    assert record["time"]
    assert record["g7"] == [{"step": "tests app (app)", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; make zone-test-one DIR=app\n)"}]
    cl.reach.assert_called_once_with(landing.team, folder, ["web/view.py", "app/a.py"], base="baseold")
    land.assert_called_once_with(landing.team.repo, folder, "integration", "currentcommit", "land fullchange (zone/app)", config=landing.team.dir / "jj-config.toml")


def test_conflicted_landing_notifies_and_does_not_record(landing, monkeypatch, capsys):
    approve(landing)
    squash(landing)
    monkeypatch.setattr(jj, "land", Mock(return_value=jj.Landing(False, None, ("app/a.py", "app/b.py"), ())))
    assert invoke(landing, "land-change", "X") == 2
    assert capsys.readouterr() == ("conflicted fullchange: back to zone/app\n  app/a.py\n  app/b.py\n", "")
    landing.team.notify.assert_called_once_with("Coord-app", "REQUEST", "fullchange conflicted on integration: app/a.py, app/b.py; the squash comes back with the same change ID to resolve and squash again")
    assert refs(landing)["refs/heads/integration"] == "baseold"
    assert not (landing.team.dir / "v55-landing.json").exists()


def test_fail_verdict_requires_failure(landing, capsys):
    pending(landing)
    assert invoke(landing, "land-verdict", "X", "fail") == 2
    assert capsys.readouterr() == ("", 'land-verdict X fail: give the failures with --failure "<file:line what>"\n')


def test_fail_verdict_resets_and_reports_failures(landing, capsys, monkeypatch):
    path = pending(landing)
    monkeypatch.setattr(cl, "squash_hunks", Mock(return_value={"app/a.py": [(3, 3)], "web/view.py": [(8, 8)]}), raising=False)
    reset_answers(landing, monkeypatch)
    assert invoke(landing, "land-verdict", "X", "fail", "--failure", "app/a.py:3 boom", "--failure", "web/view.py:8 bad") == 0
    output = capsys.readouterr()
    folder = landing.team.root / "jj-integration"
    assert output.out.splitlines() == [
        f"no CodeGraph index in {folder}: matched on the failure's stack frames alone",
        "failed fullchange: integration back on resetcommit; back to zone/app",
    ]
    assert not output.err
    assert (("bookmark", "set", "integration", "-r", "baseold", "--allow-backwards"), str(landing.team.root / "jj-integration")) in landing.calls
    assert (("abandon", "mergestale"), str(landing.team.root / "jj-integration")) in landing.calls
    assert refs(landing)["refs/heads/integration"] == "resetcommit"
    assert not path.exists()
    landing.team.notify.assert_called_once_with("Coord-app", "REQUEST", "fullchange failed: app/a.py:3 boom; web/view.py:8 bad; it comes back to the zone with the same change ID to fix and squash again")


def test_publish_refused_resets_and_removes_landing(landing, monkeypatch, capsys):
    path = pending(landing)
    reset_answers(landing, monkeypatch)
    monkeypatch.setattr(jj, "publish", Mock(side_effect=jj.PublishRefused("main", "baseold", "othercommit")))
    assert invoke(landing, "land-verdict", "X", "pass") == 3
    assert capsys.readouterr() == ("", "publish refused: base main is at othercommit, not baseold; nothing moved; integration reset to othercommit; once the orchestrator accepts the moved main (accept-positions), land it again from G6: land-change fullchange\n")
    assert refs(landing)["refs/heads/integration"] == "resetcommit"
    assert not path.exists()
    assert (("bookmark", "set", "integration", "-r", "othercommit", "--allow-backwards"), str(landing.team.root / "jj-integration")) in landing.calls


def test_published_records_base_log_and_removes_landing(landing, monkeypatch, capsys):
    path = pending(landing, [])
    publish_fake(monkeypatch)
    monkeypatch.setattr(jj, "move_zones", Mock(return_value={}))
    assert invoke(landing, "land-verdict", "X", "pass") == 0
    assert capsys.readouterr() == ("published fullchange to main at targetcommit\n", "")
    assert refs(landing)["refs/heads/main"] == "targetcommit"
    row = json.loads((landing.team.dir / "v55-published.jsonl").read_text())
    assert {k: row[k] for k in ("commit", "change_id", "zone")} == {"commit": "targetcommit", "change_id": "fullchange", "zone": "app"}
    assert row["time"]
    assert not path.exists()


def test_publish_notifies_affected_zone_and_moves_all_folders(landing, monkeypatch, capsys):
    cl.reach.return_value = ["app", "web"]
    pending(landing)
    publish_fake(monkeypatch)
    moves = Mock(return_value={"zone/app": jj.ZoneMove("moved", {}, None, None, None), "zone/web": jj.ZoneMove("moved", {}, None, None, None)})
    monkeypatch.setattr(jj, "move_zones", moves)
    assert invoke(landing, "land-verdict", "X", "pass") == 0
    assert capsys.readouterr() == ("published fullchange to main at targetcommit\nzone/app: moved\nzone/web: moved\n", "")
    landing.team.notify.assert_called_once_with("Coord-web", "NOTE", "fullchange from zone/app is on main at targetcommit: it changes your code or code you call: web/view.py, app/a.py")
    moves.assert_called_once_with(landing.team.repo, "main", {"zone/app": landing.team.root / "zwt" / "app", "zone/web": landing.team.root / "zwt" / "web"}, config=landing.team.dir / "jj-config.toml", approved={}, published="zone/app", closed={}, try_lock=ANY)


@pytest.mark.parametrize("state", ["unchanged", "changed", "conflicted", "kept"])
def test_moved_squash_outcomes(landing, monkeypatch, capsys, state):
    pending(landing, [])
    squash(landing, "web", "webchange", "webold")
    landing.answers[("log", "--no-graph", "-r", "webchange", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"')] = "webchange webold\n"
    path = approve(landing, "webold", "webchange")
    moved = landing.team.dir / "approvals" / "webnew.json"
    if state in ("changed", "kept"):
        landing.answers[("interdiff", "--from", "webold", "--to", "webnew")] = "changed\n"
    if state == "kept":
        record = json.loads(path.read_text())
        record.update({"reviewed": "webreviewed", "fix": "fix\n"})
        path.write_text(json.dumps(record))
        landing.answers[("interdiff", "--from", "webreviewed", "--to", "webnew")] = "fix\n"
    publish_fake(monkeypatch)
    conflicts = {"badcommit": ("web/b.py",)} if state == "conflicted" else {}
    moves = Mock(return_value={"zone/web": jj.ZoneMove("moved", conflicts, "changed" if state == "kept" else state, "webnew", None)})
    monkeypatch.setattr(jj, "move_zones", moves)
    assert invoke(landing, "land-verdict", "X", "pass") == 0
    output = capsys.readouterr()
    lines = ["published fullchange to main at targetcommit", "zone/web: moved"]
    if state == "unchanged":
        lines.append("re-recorded webchange webnew (moved, unchanged)")
        record = json.loads(moved.read_text())
        assert (record["commit_id"], record["zone"], record["how"], record["previous"]) == ("webnew", "web", "re-record", "webold")
        assert not path.exists()
        landing.team.notify.assert_not_called()
    elif state == "changed":
        landing.team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval")
    elif state == "kept":
        lines.append("re-recorded webchange webnew (moved, only the recorded fix since webreviewed)")
        record = json.loads(moved.read_text())
        assert (record["commit_id"], record["how"], record["previous"], record["reviewed"], record["fix"]) == (
            "webnew", "re-record-fix", "webold", "webreviewed", "fix\n")
        landing.team.notify.assert_not_called()
        assert [(args, cfg) for args, cfg in landing.configs if args[0] == "interdiff"] == [
            (("interdiff", "--from", "webold", "--to", "webnew"), str(landing.team.dir / "jj-config.toml")),
            (("interdiff", "--from", "webreviewed", "--to", "webnew"), str(landing.team.dir / "jj-config.toml")),
        ]
    else:
        lines[1] = "zone/web: moved, with conflicts"
        landing.team.notify.assert_called_once_with("Coord-web", "REQUEST", "zone/web moved onto main, with conflicts in badcommit: web/b.py")
    assert output == ("\n".join(lines) + "\n", "")
    assert moves.call_args.kwargs["approved"] == {"zone/web": "webold"}


@pytest.mark.parametrize("status,conflicts,output", [
    ("later", {}, "zone/web: not moved: its ZIT lock is held; it moves at a later pass"),
    ("requests", {}, "zone/web: not moved: a request folder sits on its work; it moves once that folder joins"),
    ("conflicted", {"c1": ("web/a.py",)}, "zone/web: not moved: conflicts to resolve"),
], ids=["later", "requests", "conflicted"])
def test_deferred_move_is_retried_for_that_zone_only(landing, monkeypatch, capsys, status, conflicts, output):
    pending(landing, [])
    publish_fake(monkeypatch)
    monkeypatch.setattr(cl, "fold_hint", Mock(return_value=None))  # a refused zone's tip is conflicted too: no fold
    moves = Mock(side_effect=[{"zone/web": jj.ZoneMove(status, conflicts, None, None, None)}, {"zone/web": jj.ZoneMove("moved", {}, None, None, None)}])
    monkeypatch.setattr(jj, "move_zones", moves)
    monkeypatch.setattr(cl, "prune_queue", Mock())
    assert invoke(landing, "land-verdict", "X", "pass") == 0
    assert capsys.readouterr() == (f"published fullchange to main at targetcommit\n{output}\n", "")
    path = landing.team.dir / "v55-moves.json"
    assert json.loads(path.read_text()) == {"web": status}
    monkeypatch.setattr(cl, "positions_hold", lambda team: False)
    monkeypatch.setattr(cl, "retry_gates_open", lambda team: True)
    cl.advance_queue(landing.team)
    assert moves.call_count == 2
    assert moves.call_args.args[2] == {"zone/web": landing.team.root / "zwt" / "web"}
    assert not path.exists()


def test_validation_finding_routes_to_publishing_zone(landing):
    (landing.team.dir / "v55-published.jsonl").write_text(json.dumps({"time": "earlier", "commit": "commit123456", "change_id": "fullchange", "zone": "app"}) + "\n")
    cl.apply_validation_findings(landing.team, "commit123456", [{"name": "web/test.py", "result": "fail"}], "now")
    assert cl.load_findings(landing.team, "validation")[0]["zone"] == "app"
    landing.team.notify.assert_called_once_with("Coord-app", "REQUEST", f"FIX-FORWARD validation#1 | zone app | test web/test.py | C commit1234 | web/test.py fails in validation at C commit1234. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {landing.manifest} squash app --fixes validation#1.")


def test_missing_integration_folder_is_made_full_at_integration(landing, monkeypatch):
    folder = landing.team.root / "jj-integration"
    folder.rmdir()
    (landing.team.dir / "jj-setup.json").write_text("{}")
    add = Mock()
    monkeypatch.setattr(jj, "add_zone_folder", add)
    cfg = landing.team.dir / "jj-config.toml"
    assert cl.integration_folder(landing.team, cfg) == folder
    add.assert_called_once_with(landing.team.repo, folder, "jj-integration", "integration", ["."], config=cfg)


def test_pending_squash_move_prints_status_only(landing, monkeypatch, capsys):
    pending(landing, [])
    squash(landing, "web", "webchange", "webold")
    publish_fake(monkeypatch)
    monkeypatch.setattr(jj, "move_zones", Mock(return_value={"zone/web": jj.ZoneMove("moved", {}, "pending", "webnew", None)}))
    assert invoke(landing, "land-verdict", "X", "pass") == 0
    assert capsys.readouterr() == ("published fullchange to main at targetcommit\nzone/web: moved\n", "")
    landing.team.notify.assert_not_called()
    assert not (landing.team.dir / "approvals").exists()


def test_failed_move_tells_orchestrator_once_and_stays_listed(landing, monkeypatch, capsys):
    pending(landing, [])
    publish_fake(monkeypatch)
    monkeypatch.setattr(jj, "move_zones", Mock(return_value={"zone/web": jj.ZoneMove("failed", {}, None, None, "jj rebase exited 1: boom")}))
    assert invoke(landing, "land-verdict", "X", "pass") == 0
    assert capsys.readouterr() == ("published fullchange to main at targetcommit\nzone/web: failed: jj rebase exited 1: boom\n", "")
    landing.team.notify.assert_called_once_with("orc", "NOTE", "move of zone/web failed: jj rebase exited 1: boom")
    path = landing.team.dir / "v55-moves.json"
    assert path.is_file(), "failed zone must remain listed for retry"
    assert json.loads(path.read_text()) == {"web": "failed: jj rebase exited 1: boom"}


@pytest.mark.parametrize("held", [True, False], ids=["zit-lock-held", "zit-lock-free-during-merge"])
def test_land_change_ignores_zit_lock(landing, monkeypatch, capsys, held):
    squash(landing)
    approve(landing)
    acquired = []

    def merge(*args, **kwargs):
        if not held:
            try:
                with jj.zit_lock(landing.team.repo, "zone/app", lock=cl.try_exclusive):
                    acquired.append(True)
            except BlockingIOError:
                acquired.append(False)
        return jj.Landing(True, "mergecommit", (), ())

    land = Mock(side_effect=merge)
    monkeypatch.setattr(jj, "land", land)
    with jj.zit_lock(landing.team.repo, "zone/app") if held else nullcontext():
        result = invoke(landing, "land-change", "X")
    assert result == 0
    if not held:
        assert acquired == [True]
    land.assert_called_once()
    assert land.call_args.args[3] == "currentcommit"
    assert "landed fullchange on integration at mergecommit\n" in capsys.readouterr().out


def test_land_change_ignores_squash_no_longer_out_and_missing_folder(landing, monkeypatch, capsys):
    approve(landing)
    squash(landing)
    landing.answers[place_read("fullchange")] = "currentcommit published\n"
    missing = landing.team.root / "zwt" / "web"
    missing.rmdir()
    land = Mock(return_value=jj.Landing(True, "mergecommit", (), ()))
    monkeypatch.setattr(jj, "land", land)
    assert invoke(landing, "land-change", "X") == 5
    assert capsys.readouterr() == ("", "land-change X: no zone's squash out is at currentcommit\n")
    land.assert_not_called()
    assert all(cwd != str(missing) for _, cwd in landing.calls)


@pytest.mark.parametrize("command", ["land-change", "approve"])
def test_empty_revision_reports_library_resolution_error(landing, capsys, command):
    landing.answers[("log", "--no-graph", "-r", "X", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"')] = ""
    assert invoke(landing, command, "X") == 1
    assert capsys.readouterr() == ("", f"{command} X: cannot resolve X to one change: ''\n")


def test_unknown_revision_reports_jj_error(landing, monkeypatch, capsys):
    fake = jj.subprocess.run

    def unknown(argv, **kwargs):
        if tuple(argv[3:6]) == ("log", "--no-graph", "-r"):
            return SimpleNamespace(returncode=1, stdout="", stderr='Error: Revision "X" doesn\'t exist\n')
        return fake(argv, **kwargs)

    monkeypatch.setattr(jj.subprocess, "run", unknown)
    assert invoke(landing, "land-change", "X") == 1
    assert capsys.readouterr() == ("", 'land-change X: jj log --no-graph exited 1: Error: Revision "X" doesn\'t exist\n')


@pytest.mark.parametrize(
    "zones, before, concurrent, expected",
    [
        (["app", "web", "gone"], {"gone": "failed: boom", "app": "failed: old"}, None,
         {"gone": "failed: boom", "app": "published: failed-after-publish", "web": "failed-after-publish"}),
        (["app", "gone"], {"gone": "later"}, None, {"app": "published: failed-after-publish"}),
        (["app", "gone"], {}, {"lib": cl.PUBLISHED_MARK + "later"},
         {"lib": cl.PUBLISHED_MARK + "later", "app": "published: failed-after-publish"}),
    ],
    ids=["keep-folderless-failure", "drop-folderless-nonfailure", "concurrent-mark-survives"],
)
def test_move_raise_updates_record(landing, monkeypatch, zones, before, concurrent, expected):
    pending(landing, [])
    publish_fake(monkeypatch)
    monkeypatch.setattr(cl, "v55_zones", lambda team: zones)
    moves = landing.team.dir / cl.MOVES_FILE
    moves.write_text(json.dumps(before))
    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=jj.JjError("move failed")))
    if concurrent is not None:
        folderless_failures = cl.folderless_failures

        def concurrent_write(*args):
            moves.write_text(json.dumps(concurrent))
            return folderless_failures(*args)

        monkeypatch.setattr(cl, "folderless_failures", concurrent_write)

    assert invoke(landing, "land-verdict", "X", "pass") == 1
    assert json.loads(moves.read_text()) == expected


def test_move_raise_folder_appears_after_snapshot_keeps_failure(landing, monkeypatch):
    pending(landing, [])
    publish_fake(monkeypatch)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "gone"])
    moves = landing.team.dir / cl.MOVES_FILE
    moves.write_text(json.dumps({"gone": "failed: x"}))
    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=jj.JjError("move failed")))
    target = landing.team.root / "zwt/gone"
    real_is_dir = Path.is_dir
    seen = []

    def is_dir(folder):
        if folder == target:
            seen.append(folder)
            return len(seen) > 1
        return real_is_dir(folder)

    monkeypatch.setattr(Path, "is_dir", is_dir)
    assert invoke(landing, "land-verdict", "X", "pass") == 1

    assert json.loads(moves.read_text()) == {"gone": "failed: x", "app": "published: failed-after-publish"}
    assert len(seen) == 1


def test_failed_post_publish_moves_are_recorded_and_retried(landing, monkeypatch, capsys):
    path = pending(landing, [])
    publish_fake(monkeypatch)
    moves = Mock(side_effect=[jj.JjError("move broke"), {
        "zone/app": jj.ZoneMove("moved", {}, None, None, None),
        "zone/web": jj.ZoneMove("moved", {}, None, None, None),
    }])
    monkeypatch.setattr(jj, "move_zones", moves)
    monkeypatch.setattr(cl, "prune_queue", Mock())
    assert invoke(landing, "land-verdict", "X", "pass") == 1
    assert capsys.readouterr() == ("published fullchange to main at targetcommit\n", "land-verdict X: moves after the publish failed: move broke; every zone with a folder is retried at the next queue-run pass that gets past its checks, and a failed zone with no folder stays listed until its folder returns\n")
    assert refs(landing)["refs/heads/main"] == "targetcommit"
    row = json.loads((landing.team.dir / "v55-published.jsonl").read_text())
    assert {k: row[k] for k in ("commit", "change_id", "zone")} == {"commit": "targetcommit", "change_id": "fullchange", "zone": "app"}
    assert not path.exists()
    moves_path = landing.team.dir / "v55-moves.json"
    recorded = json.loads(moves_path.read_text())
    assert set(recorded) == {"app", "web"}
    assert all(isinstance(status, str) and status for status in recorded.values())
    monkeypatch.setattr(cl, "positions_hold", lambda team: False)
    monkeypatch.setattr(cl, "retry_gates_open", lambda team: True)
    cl.advance_queue(landing.team)
    assert moves.call_count == 2
    assert moves.call_args.args[2] == {"zone/app": landing.team.root / "zwt" / "app", "zone/web": landing.team.root / "zwt" / "web"}
    assert not moves_path.exists()


def test_zit_checks_version_before_new_in_zone_folder(landing, monkeypatch, capsys):
    monkeypatch.setattr(cl, "zit_passes", lambda team, folder, zone: True)
    cl.git.return_value = SimpleNamespace(stdout="zonecommit\n", stderr="", returncode=0)
    assert invoke(landing, "zit", "app") == 0
    assert capsys.readouterr() == ("zit app: PASS\n", "")
    assert landing.calls == [(("--ignore-working-copy", "file", "list", "-r", "zonecommit"), str(landing.team.repo)),
                             (("--version",), str(landing.team.root / "zwt" / "app")),
                             (("--ignore-working-copy", "sparse", "list"), str(landing.team.root / "zwt" / "app")),
                             (("sparse", "set", "--add", "app"), str(landing.team.root / "zwt" / "app")),
                             (("--version",), str(landing.team.root / "zwt" / "app")),
                             (("new", "zone/app"), str(landing.team.root / "zwt" / "app")),
                             (("--ignore-working-copy", "file", "list", "-r", "zone/app"),
                              str(landing.team.root / "zwt" / "app")),
                             (("--ignore-working-copy", "diff", "--name-only", "--from",
                               "heads(::zone/app & ::main)", "--to", "zone/app"),
                              str(landing.team.root / "zwt" / "app"))]


def test_land_change_rereads_commit_at_g6_read(landing, monkeypatch, capsys):
    # A rework between finding the zone and the read of the squash's commit keeps the change ID and changes its commit.
    squash(landing)
    approve_zone(landing, "currentcommit")
    found = cl.zone_squash_commit

    def rework(team, zone, cfg):
        commit = found(team, zone, cfg)
        landing.answers[("log", "--no-graph", "-r", "fullchange", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"')] = "fullchange reworkcommit\n"
        return commit

    monkeypatch.setattr(cl, "zone_squash_commit", rework)
    landing.answers[("interdiff", "--from", "currentcommit", "--to", "reworkcommit")] = "changed\n"
    land = Mock(return_value=jj.Landing(True, "mergecommit", (), ()))
    monkeypatch.setattr(jj, "land", land)
    assert invoke(landing, "land-change", "X") == 3
    assert capsys.readouterr() == ("", "land-change X: changed since its approval at currentcommit; Kong reviews it again\n")
    land.assert_not_called()
    assert not any(args and args[0] in ("new", "bookmark") for args, _ in landing.calls)


@pytest.mark.parametrize("swap_at", [1, 2], ids=["before-g6-read", "at-g6-commit-read"])
def test_land_change_refuses_another_squash_at_g6_read(landing, monkeypatch, capsys, swap_at):
    # A withdraw and a new squash must not land another change under fullchange's name.
    squash(landing)
    approve_zone(landing, "currentcommit")
    if swap_at == 2:
        approve_zone(landing, "othercommit")
    found = cl.zone_squash_commit
    calls = 0

    def resquash(team, zone, cfg):
        nonlocal calls
        calls += 1
        if calls == 1:
            commit = found(team, zone, cfg)
        if calls == swap_at:
            squash(landing, change="otherchange", commit="othercommit")
            landing.answers[("log", "--no-graph", "-r", "otherchange", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"')] = "otherchange othercommit\n"
        if calls == 1:
            return commit
        return found(team, zone, cfg)

    monkeypatch.setattr(cl, "zone_squash_commit", resquash)
    land = Mock(return_value=jj.Landing(True, "mergecommit", (), ()))
    monkeypatch.setattr(jj, "land", land)
    assert invoke(landing, "land-change", "X") == 5
    assert capsys.readouterr() == ("", "land-change X: no zone's squash record holds fullchange\n")
    land.assert_not_called()
    assert not (landing.team.dir / "v55-landing.json").exists()


def blast_stand_in(monkeypatch, folder, stdout):
    (folder / ".codegraph").mkdir()
    monkeypatch.setattr(cl, "CG", "cg-stand-in")
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/usr/local/bin/cg-stand-in" if name == "cg-stand-in" else None)
    seen = []

    def run(argv, **kwargs):
        if argv == ["make", "-n", "--no-print-directory", "check"]:
            return SimpleNamespace(returncode=2, stdout="", stderr="No rule to make target 'check'")
        seen.append(argv)
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(cl, "subprocess", SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired,
                                                          PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL))
    return seen


def test_clean_landing_lists_blast_symbols_and_callers(landing, monkeypatch, capsys):
    approve(landing)
    squash(landing)
    monkeypatch.setattr(jj, "land", Mock(return_value=jj.Landing(True, "mergecommit", (), ())))
    folder = landing.team.root / "jj-integration"
    seen = blast_stand_in(monkeypatch, folder, json.dumps({
        "seeds": [{"name": "view", "kind": "function", "path": "web/view.py", "span": "L3-L9"}],
        "impacted": [{"name": "render", "kind": "function", "path": "app/a.py", "span": "L12-L20"},
                     {"name": "page", "kind": "function", "path": "app/page.py", "span": "L4-L8"}]}))
    assert invoke(landing, "land-change", "X") == 0
    assert capsys.readouterr() == ("landed fullchange on integration at mergecommit\n"
                                   "changed functions and their callers (codegraph blast):\n"
                                   "  view (web/view.py:L3-L9)\n"
                                   "    called by render (app/a.py:12)\n"
                                   "    called by page (app/page.py:4)\n"
                                   f"G7: run these commands in {folder}, and only these:\n"
                                   "--- G7 step 1 of 1: tests app (app) ---\n"
                                   "( export GROUP=integration CODETEAM_TEST_GROUP=integration; make zone-test-one DIR=app\n)\n"
                                   "--- end of G7 step 1 ---\n"
                                   f"{PLACELESS}\n", "")
    assert seen == [["cg-stand-in", "blast", "-b", "baseold", "-f", "json", "--strict", "-p", str(folder)]]
    record = json.loads((landing.team.dir / "v55-landing.json").read_text())
    assert record["changed"] == ["web/view.py", "app/a.py", "app/page.py"]
    assert record["g7"] == [{"step": "tests app (app)", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; make zone-test-one DIR=app\n)"}]


@pytest.mark.parametrize("stdout", ["no index here", "[]", '{"seeds": [{"name": "view"}]}'])
def test_unreadable_blast_falls_back_to_changed_files(landing, monkeypatch, capsys, stdout):
    approve(landing)
    squash(landing)
    monkeypatch.setattr(jj, "land", Mock(return_value=jj.Landing(True, "mergecommit", (), ())))
    folder = landing.team.root / "jj-integration"
    blast_stand_in(monkeypatch, folder, stdout)
    assert invoke(landing, "land-change", "X") == 0
    assert capsys.readouterr() == (f"landed fullchange on integration at mergecommit\nno CodeGraph index in {folder}: changed files listed instead\n  web/view.py\n  app/a.py\nG7: run these commands in {folder}, and only these:\n--- G7 step 1 of 1: tests app (app) ---\n( export GROUP=integration CODETEAM_TEST_GROUP=integration; make zone-test-one DIR=app\n)\n--- end of G7 step 1 ---\n{PLACELESS}\n", "")
    record = json.loads((landing.team.dir / "v55-landing.json").read_text())
    assert record["changed"] == ["web/view.py", "app/a.py"]


@pytest.mark.parametrize("verdict", ["pass", "fail"])
def test_verdict_checks_g7_slow_tests_once_before_action(landing, monkeypatch, verdict):
    path = pending(landing)
    record = json.loads(path.read_text())
    record["g7"] = [{"step": "tests app (app)", "command": "make DIR=app"}]
    path.write_text(json.dumps(record))
    slow = Mock()
    monkeypatch.setattr(cl, "g7_slow_tests", slow, raising=False)
    action = Mock(side_effect=lambda *args, **kwargs: slow.assert_called_once_with(landing.team, landing.team.root / "jj-integration", record))
    monkeypatch.setattr(cl, "fail_landing" if verdict == "fail" else "publish_landing", action)
    args = ("land-verdict", "X", verdict, "--failure", "app/a.py:3 bad") if verdict == "fail" else ("land-verdict", "X", verdict)
    assert invoke(landing, *args) == 0
    slow.assert_called_once_with(landing.team, landing.team.root / "jj-integration", record)
    action.assert_called_once()


def test_comment_only_landing_skips_g7(landing, monkeypatch, capsys):
    approve(landing)
    squash(landing)
    monkeypatch.setattr(jj, "land", Mock(return_value=jj.Landing(True, "mergecommit", (), ())))
    monkeypatch.setattr(cl, "comment_only_squash", Mock(return_value=True))
    publish = Mock()
    monkeypatch.setattr(cl, "publish_landing", publish)
    assert invoke(landing, "land-change", "X") == 0
    record = json.loads((landing.team.dir / "v55-landing.json").read_text())
    assert "g7" not in record
    assert "G7:" not in capsys.readouterr().out
    cl.reach.assert_not_called()
    cl.zone_steps.assert_not_called()
    publish.assert_called_once()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

# codechi:test zit
"""The hourly cleanup pass must leave work intact when it cannot prove a tree is idle."""
from contextlib import nullcontext
from unittest.mock import Mock

import pytest
from dan.landing.review import ended, idle, records
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case


def test_missing_or_incomplete_tree_record(shared_files):
    team, ports = review_case(shared_files)
    path = team.wo_file("w")
    assert records.tree_record(path, ports=ports) is None
    shared_files.write_text(path, '{"wo":')
    assert records.tree_record(path, ports=ports) is None
    team.save_wo({"wo": "w"})
    assert records.tree_record(path, ports=ports) == {"wo": "w"}


def test_idle_zone_skips_locked_tree_and_checks_next(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    root = team.root / "zwt"
    for name in ("busy", "ready"):
        shared_files.ensure_folder(root / name)
    shared_files.write_text(root / "other", "")
    ports.try_exclusive = Mock()

    def probe(repo, bookmark, *, lock):
        assert repo == team.repo and lock is ports.try_exclusive
        if bookmark == "zone/busy":
            raise BlockingIOError
        assert bookmark == "zone/ready"
        return nullcontext()

    ports.zit_lock = probe
    monkeypatch.setattr(idle, "git_last_activity", Mock(return_value=(10, None)))
    clean = Mock()
    monkeypatch.setattr(idle, "_clean_idle_make", clean)
    idle._clean_idle_zone_folders(team, 60, ports=ports)
    clean.assert_called_once_with(root / "ready", 10, 60, ports=ports)


@pytest.mark.parametrize("spent", [False, True], ids=["gate", "kept-moving"])
def test_rebased_join_keeps_new_zone_boundary(shared_files, monkeypatch, spent):
    from dan.landing.folders.kept_moving import KEPT_MOVING

    assert KEPT_MOVING == 7
    team, ports = review_case(shared_files)
    rec = {"wo": "work", "tree": str(team.root / "work"), "bookmark": "zone/a", "zone": "a", "zone_boundary": "old"}
    team.save_wo(rec)

    def join(team, args):
        assert args.wo == "work"
        team.save_wo(dict(rec, zone_boundary="new"))
        raise SystemExit(KEPT_MOVING if spent else ports.GATE)

    ports.try_exclusive = Mock()
    ports.tool_check = Mock(return_value=0)
    ports.cmd_join = Mock(side_effect=join)
    ports.zit_lock = Mock(return_value=nullcontext())
    ended._finish_ended_folders_join(team, rec, ports=ports)
    saved = team.wo("work")
    assert saved == (dict(rec, zone_boundary="new") if spent else
                     dict(rec, zone_boundary="new", finish_moved=ports.now()))
    monkeypatch.setattr(ended, "live_cwd_pid", lambda *_: None)
    monkeypatch.setattr(ended, "_finish_ended_folders_own", lambda *_, **__: "own")
    ports.uncommitted = Mock(return_value="")
    ended._finish_ended_folders_finish(team, saved, ports=ports)
    assert ports.cmd_join.call_count == (2 if spent else 1)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, ended, 'cmd_join', 'git', 'now', 'tool_check', 'uncommitted')
    isolate(monkeypatch, idle, 'git', 'now')


@pytest.mark.parametrize("suffix", ["landed", "retired"])
def test_idle_ignores_finished_records(shared_files, monkeypatch, suffix):
    team, ports = review_case(shared_files)
    path = team.dir / f"wo/work.{suffix}.json"
    shared_files.ensure_folder(team.repo)
    ports.save_record(path, {"wo": "work", "tree": str(team.repo)})
    before = shared_files.read_text(path)
    activity = Mock()
    monkeypatch.setattr(idle, "git_last_activity", activity)
    idle.clean_idle(team, ports=ports)
    activity.assert_not_called()
    team.notify.assert_not_called()
    assert not shared_files.exists(team.wo_file("work")) and shared_files.read_text(path) == before


def test_idle_checks_only_paths_reported_by_git(shared_files, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import call

    team, ports = review_case(shared_files)
    tree = team.repo
    shared_files.ensure_folder(tree / "junk")
    ports.clock.sleep(20)
    shared_files.write_text(tree / "edited", "work")
    edited = ports.clock.now()
    ports.clock.sleep(20)
    shared_files.write_text(tree / "junk/ignored", "build")
    info = Mock(wraps=shared_files.info)
    monkeypatch.setattr(shared_files, "info", info)
    ports.git = Mock(side_effect=[SimpleNamespace(returncode=0, stdout="10"),
                                  SimpleNamespace(stdout="R  before -> edited\n")])
    assert idle.git_last_activity(tree, ports=ports) == (edited, None)
    assert ports.git.call_args_list == [call(tree, "log", "-1", "--format=%ct", check=False),
                                        call(tree, "status", "--porcelain", "--untracked-files=all", check=False)]
    info.assert_called_once_with(tree / "edited")


@pytest.mark.parametrize("reason", ["locked", "failed", "conflict", "pass"])
def test_ended_join_probes_before_check_and_only_joins_a_pass(shared_files, reason, capsys):
    team, ports = review_case(shared_files)
    rec = dict(wo="w", tree=str(team.repo), bookmark="zone/app", zone="app")
    team.save_wo(rec)
    ports.zit_lock = Mock(return_value=nullcontext())
    ports.tool_check = Mock(return_value=2 if reason == "failed" else 0)
    ports.cmd_join = Mock(side_effect=SystemExit(2) if reason == "conflict" else None)
    path = team.dir / "v55-change-app.lock"
    token = shared_files.lock(path, mode=0o666) if reason == "locked" else None
    try:
        ended._finish_ended_folders_join(team, rec, ports=ports)
    finally:
        if token is not None:
            shared_files.unlock(token)
    ports.zit_lock.assert_not_called()
    assert team.wo("w") == rec
    assert ports.tool_check.called == (reason != "locked")
    assert ports.cmd_join.called == (reason in ("conflict", "pass"))
    output = capsys.readouterr().out
    if reason == "failed":
        assert "kept w: tool-check exit 2" in output
    elif reason == "conflict":
        assert "kept w: join exit 2" in output
    else:
        assert not output


@pytest.mark.parametrize("held_set,partners", [(True, []), (False, ["web"]), (False, [])])
def test_ended_record_protects_partner_commits(shared_files, held_set, partners, capsys):
    team, ports = review_case(shared_files)
    shared_files.ensure_folder(team.repo)
    rec = dict(wo="w", tree=str(team.repo), zone="app", workspace="rwt-w", v55_set=held_set)
    team.save_wo(rec)
    ports.request_partners = Mock(return_value=partners)
    selected = ended._finish_ended_folders_record(team, team.wo_file("w"), ports=ports)
    assert selected == (None if held_set or partners else rec)
    assert ("kept w: in a landing set" in capsys.readouterr().out) == bool(held_set or partners)
    assert team.wo("w") == rec

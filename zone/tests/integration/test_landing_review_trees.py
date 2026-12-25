# codechi:test zit
"""The hourly cleanup pass must leave work intact when it cannot prove a tree is idle."""
from contextlib import nullcontext
from unittest.mock import Mock

import pytest
from dan.landing.review import ended, idle, records, retire
from dan.model.process import Result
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


def test_idle_zone_cleans_each_zone_folder(shared_files):
    from types import SimpleNamespace

    team, ports = review_case(shared_files)
    root = team.root / "zwt"
    for name in ("busy", "ready"):
        shared_files.ensure_folder(root / name / "target")
    shared_files.write_text(root / "other", "")
    ports.bin_dir = team.root / "bin"
    ports.here = ports.bin_dir
    shared_files.ensure_folder(team.root / "zone")
    shared_files.write_text(team.root / "zone/zone.mk", "CLEAN_DIRS ?= target\n")
    ports.git = Mock(side_effect=lambda tree, *args, **kwargs: SimpleNamespace(
        returncode=0, stdout="10" if args[0] == "log" else "", stderr=""))
    jobs = []
    held = Result(2, b"zone-clean: held by pid 4242 (make zone-zit)\n")
    ports.proc.programs["make"] = lambda job: (jobs.append(job) or 0, held if job.cwd.endswith("busy") else Result(0))
    ports.clock.sleep(71)
    idle._clean_idle_zone_folders(team, 60, ports=ports)
    assert sorted(job.cwd for job in jobs) == [str(root / "busy"), str(root / "ready")]


@pytest.mark.parametrize("reason", ["dirty", "unreadable"])
def test_retirement_preserves_unverified_tree(shared_files, capsys, reason):
    team, ports = review_case(shared_files)
    path = team.dir / "wo/work.landed.json"
    tree = team.root / "wo/work"
    shared_files.ensure_folder(tree)
    rec = {"wo": "work", "tree": str(tree)}
    ports.save_record(path, rec)
    before = shared_files.read_text(path)
    ports.git = Mock()
    ports.own_work_tree = Mock(return_value=True)
    ports.uncommitted = Mock(return_value=reason == 'dirty')
    ports.security_findings = Mock(side_effect=ValueError('invalid'))
    retire._remove_finished_v54_trees_remove(team, path, rec, ports=ports)
    ports.git.assert_not_called()
    assert shared_files.is_dir(tree) and shared_files.read_text(path) == before
    expected = f"uncommitted changes in {tree}" if reason == "dirty" else "its review findings cannot be read: invalid"
    assert capsys.readouterr().out == f"kept work: {expected}\n"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, ended, 'cmd_join', 'git', 'live_cwd_pid', 'now', 'remove_request_tree',
            'retire_request', 'tool_check', 'uncommitted')
    isolate(monkeypatch, idle, 'git', 'now')
    isolate(monkeypatch, retire, 'git', 'now', 'own_work_tree', 'save_record', 'security_findings', 'uncommitted')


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


@pytest.mark.parametrize("suffix", ["landed", "retired"])
def test_finished_clean_tree_removed_and_record_retained(shared_files, suffix):
    import json

    team, ports = review_case(shared_files)
    path = team.dir / f"wo/work.{suffix}.json"
    tree = team.root / "wo/work"
    shared_files.ensure_folder(tree)
    rec = {"wo": "work", "tree": str(tree), "zone": "app"}
    ports.save_record(path, rec)
    ports.git = Mock()
    ports.own_work_tree = Mock(return_value=True)
    ports.uncommitted = Mock(return_value=False)
    ports.security_findings = Mock(return_value=[])
    retire.remove_finished_v54_trees(team, ports=ports)
    assert not shared_files.exists(tree)
    assert json.loads(shared_files.read_text(path)) == dict(rec, tree_removed=ports.now())
    assert [call.args[1:3] for call in ports.git.call_args_list] == [("worktree", "remove"), ("worktree", "prune")]


def test_idle_carried_order_retired_without_force(shared_files, monkeypatch):
    from types import SimpleNamespace

    team, ports = review_case(shared_files)
    tree = team.root / "wo/work"
    shared_files.ensure_folder(tree)
    team.save_wo(dict(wo="work", tree=str(tree), cut="1970-01-01T00:00:00+00:00"))
    ports.clock.sleep(7 * 3600)
    ports.git = Mock(return_value=SimpleNamespace(stdout="1"))
    ports.unlanded_commits = Mock(return_value=[])
    monkeypatch.setattr(retire, "git_last_activity", Mock(return_value=(1, None)))
    retire_order = Mock()
    monkeypatch.setattr(retire, "cmd_wo_retire", retire_order)
    retire.remove_finished_v54_trees(team, ports=ports)
    retire_order.assert_called_once_with(team, SimpleNamespace(wo="work", force=False, reason="carried"), ports=ports)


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


@pytest.mark.parametrize(
    "wo,workspace,own,skipped",
    [
        pytest.param("agent-a389bfa77b12c3565", "rwt-agent-a389bfa77b12c3565", "", True, id="agent-abandon"),
        pytest.param("agent-a389bfa77b12c3565", "rwt-agent-a389bfa77b12c3565", "commit", True, id="agent-join"),
        pytest.param("w", "rwt-w", "", False, id="plain-abandon"),
    ],
)
def test_ended_skips_agent_worktrees(shared_files, capsys, wo, workspace, own, skipped):
    from types import SimpleNamespace

    team, ports = review_case(shared_files)
    shared_files.ensure_folder(team.repo)
    rec = dict(wo=wo, workspace=workspace, tree=str(team.repo), zone="app", bookmark="zone/app",
               cut="1970-01-01T00:00:00+00:00")
    team.save_wo(rec)
    before = shared_files.read_text(team.wo_file(wo))
    ports.clock.sleep(7 * 3600)
    ports.git = Mock(side_effect=lambda tree, *args, **kwargs: SimpleNamespace(
        returncode=0, stdout={"log": "1", "status": "", "rev-list": own}[args[0]]))
    ports.request_partners = Mock(return_value=[])
    ports.live_cwd_pid = Mock(return_value=None)
    ports.uncommitted = Mock(return_value=False)
    ports.try_exclusive = Mock()
    ports.zit_lock = Mock(return_value=nullcontext())
    ports.tool_check = Mock(return_value=0)
    ports.cmd_join = Mock()
    ports.remove_request_tree = Mock()
    ports.retire_request = Mock()

    ended.finish_ended_folders(team, ports=ports)

    ports.tool_check.assert_not_called()
    ports.cmd_join.assert_not_called()
    if skipped:
        ports.remove_request_tree.assert_not_called()
        ports.retire_request.assert_not_called()
        assert team.wo(wo) == rec
        assert shared_files.read_text(team.wo_file(wo)) == before
        assert not shared_files.exists(team.dir / "wo/agent-a389bfa77b12c3565.retired.json")
        assert capsys.readouterr().out == (
            "skipped agent-a389bfa77b12c3565: a Claude agent worktree "
            "(rwt-agent-a389bfa77b12c3565); queue-run neither proves nor removes it\n"
        )
    else:
        ports.remove_request_tree.assert_called_once_with(team, rec)
        ports.retire_request.assert_called_once_with(team, rec, "abandoned")
        assert capsys.readouterr().out == ""

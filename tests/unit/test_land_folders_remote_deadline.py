from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders.remote_push import push_to_remote
from dan.landing.folders.unique_work import keep_unique_work
from dan.landing.folders.zone_push import land_zone
from dan.model.errors import GitError
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("setting,expected", [(None, 120), (7, 7)])
@pytest.mark.parametrize("to_zone,reads", [(True, 2), (False, 1)])
def test_push_to_remote(setting, expected, to_zone, reads):
    ports = folder_case()
    team = RequestTeam(ports)
    team.m["land"] = {"zone_remote": "/remote"}
    if setting is not None:
        team.m["land"]["git_remote_timeout_seconds"] = setting
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.init("/remote")
    tip = git.commit(repo, "tip", allow_empty=True)
    git.remote_refs = Mock(wraps=git.remote_refs)
    git.push_ref = Mock(wraps=git.push_ref)
    ref, sha = push_to_remote(ports, team, "app", tip, to_zone=to_zone)
    assert sha == tip and git.refs("/remote")[ref] == tip
    assert [c.kwargs.get("timeout") for c in git.remote_refs.call_args_list] == [expected] * reads
    assert [c.kwargs.get("timeout") for c in git.push_ref.call_args_list] == [expected]


@pytest.mark.parametrize("setting,expected", [(None, 120), (7, 7)])
@pytest.mark.parametrize("deadline", [False, True], ids=["success", "deadline"])
def test_keep_unique_work(setting, expected, deadline):
    ports = folder_case()
    team = RequestTeam(ports)
    team.m["land"] = {"zone_remote": "/remote"}
    if setting is not None:
        team.m["land"]["git_remote_timeout_seconds"] = setting
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.init("/remote")
    tip = git.commit(repo, "tip", allow_empty=True)
    git.update_ref(repo, "refs/heads/req/app/work", tip)
    git.remote_refs = Mock(wraps=git.remote_refs)
    git.push_ref = Mock(wraps=git.push_ref)
    if deadline:
        git.remote_seconds = 121
        with pytest.raises(GitError) as error:
            keep_unique_work(ports, team, {"zone": "app", "workspace": "work"},
                             team.root / "missing", joined=True)
        assert error.value.timeout == expected
        assert f"timed out after {expected}s" in str(error.value)
        git.push_ref.assert_not_called()
        assert git.refs("/remote") == {}
        return
    ref, sha = keep_unique_work(ports, team, {"zone": "app", "workspace": "work"},
                                team.root / "missing", joined=True)
    assert ref.startswith("refs/heads/checkpoint/2.x/app/") and sha == tip
    assert git.refs("/remote")[ref] == tip
    assert [c.kwargs.get("timeout") for c in git.remote_refs.call_args_list] == [expected, expected]
    assert [c.kwargs.get("timeout") for c in git.push_ref.call_args_list] == [expected]


@pytest.mark.parametrize("setting,message", [(None, "timed out after 120s"), (7, "timed out after 7s")])
def test_land_zone(setting, message, capsys):
    ports = folder_case()
    team = RequestTeam(ports)
    team.m["land"] = {"zone_remote": "/remote"}
    if setting is not None:
        team.m["land"]["git_remote_timeout_seconds"] = setting
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.init("/remote")
    tip = git.commit(repo, "tip", allow_empty=True)
    git.remote_seconds = 121
    assert land_zone(ports, team, "app", tip) == 7
    assert message in capsys.readouterr().out
    assert len(team.notifications) == 1
    recipient, kind, text = team.notifications[0]
    assert (recipient, kind) == ("Orchestrator", "NOTE") and message in text

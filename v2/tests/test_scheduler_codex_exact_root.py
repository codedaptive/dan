# codechi:test zit
from dataclasses import replace
from functools import partial
from unittest.mock import Mock

import pytest

from dan.fakes.git import FakeGit
from dan.runtime.codex_launch_argv import codex_launch_argv
from dan.scheduler.codex_launch import codex_launch
from dan.team.team import Team
from dan.testing.scheduler_codex import codex_version_stand_in, install_record_stand_in
from dan.testing.team import SAVE_PUSH_OFF
from loop_support import make_runtime


@pytest.mark.parametrize("seat_path,git_refused,approved", [
    pytest.param("linked", False, True, id="linked-worktree"),
    pytest.param("repo", False, False, id="main-worktree"),
    pytest.param("linked/child", False, False, id="worktree-descendant"),
    pytest.param("linked", True, False, id="git-refusal"),
])
def test_codex_launch_approved_repo_root(tmp_path, team_inputs, seat_path, git_refused, approved):
    repo, linked = tmp_path / "repo", tmp_path / "linked"
    record = install_record_stand_in("/synthetic/codex")
    team = Team(*team_inputs(tmp_path, lanes=["a"], record=record, manifest={
        "repo": "~/repo",
        "lanes": [{"name": "a", "path": ".", "workdir": str(tmp_path / seat_path), "harness": "codex"}],
    }), SAVE_PUSH_OFF)
    files = team.ports.files
    files.ensure_folder(team.home / "roles")
    files.write_text(team.home / "roles" / "a.md", "synthetic role")
    codex_home = tmp_path / "home" / ".codex"
    hooks = codex_home / "plugins/cache/dan-team/ccdan/1.0.0/hooks"
    files.ensure_folder(hooks)
    files.write_text(hooks / "hooks.json", "{}")
    team.codex_profile_write = Mock(return_value=codex_home / "seat.config.toml")
    team.read_codex_policy = Mock(return_value=None)
    team.codex_launch_argv = codex_launch_argv
    rt = make_runtime(team, log=[].append)
    codex_version_stand_in(rt.ports.proc, "/synthetic/codex", b"codex-cli 0.179.0\n")
    git = FakeGit(team.ports.clock)
    if not git_refused:
        git.init(str(repo))
        git.commit(str(repo), "initial", allow_empty=True)
        git.add_worktree(str(repo), str(linked), "HEAD", detached=True)
    rt.ports = replace(rt.ports, files=files, clock=team.ports.clock, session_git=git,
                       child_env=partial(dict, HOME=str(tmp_path / "home"), CODEX_HOME=str(codex_home)))
    rt.files, rt.clock = files, team.ports.clock

    result = codex_launch(rt, team.session("a"), {})

    assert result is not None
    team.codex_profile_write.assert_called_once()
    assert team.codex_profile_write.call_args.kwargs.get("approved_repo_root") == (str(repo) if approved else None)

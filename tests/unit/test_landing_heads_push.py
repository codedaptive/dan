import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.publication.heads_publish import publish_heads
from dan.landing.publication.heads_push import push_heads
from dan.landing.publication.heads_retry import cmd_heads_push
from dan.model.errors import GitError
from dan.paths.landing import PUBLISHED_FILE


@pytest.mark.parametrize("case", ["pushed", "mismatch", "failed"])
def test_push_heads(landing_case, case):
    ports, team = landing_case
    git, repo, remote = ports.git_history, str(team.repo), "/remote"
    ref = "refs/heads/develop-2.x"
    git.init(repo)
    git.init(remote)
    base = git.commit(repo, "base", allow_empty=True)
    tip = git.commit(repo, "landed", allow_empty=True)
    other = git.commit_tree(repo, git.write_tree(repo), (base,), "other")
    if case == "failed":
        git.push_ref(repo, remote, ref, other)
    if case == "mismatch":
        git.remote_refs = lambda *a, **kw: {ref: base}
    result = push_heads(git, repo, remote, ref, tip)
    expected = {"outcome": case, "remote": remote, "ref": ref, "commit": tip,
                "read_back": {"pushed": tip, "mismatch": base, "failed": other}[case]}
    if case == "failed":
        expected["error"] = "not a fast-forward"
    assert result == expected
    assert git.refs(remote) == {ref: other if case == "failed" else tip}


@pytest.mark.parametrize("case", ["pushed", "failed", "mismatch", "unread", "unset"])
def test_publish_heads(landing_case, capsys, case):
    ports, team = landing_case
    git, repo, remote = ports.git_history, str(team.repo), "/remote"
    ref = "refs/heads/develop-2.x"
    git.init(repo)
    git.init(remote)
    base = git.commit(repo, "base", allow_empty=True)
    tip = git.commit(repo, "landed", allow_empty=True)
    other = git.commit_tree(repo, git.write_tree(repo), (base,), "other")
    team.m["base"] = "develop-2.x"
    if case != "unset":
        team.m["heads_remote"] = remote
    if case == "failed":
        git.push_ref(repo, remote, ref, other)
    if case == "mismatch":
        git.remote_refs = lambda *a, **kw: {ref: base}
    if case == "unread":
        git.remote_refs = Mock(side_effect=GitError("no route\n  to host"))
    assert publish_heads(ports, team, tip) == (7 if case in ("failed", "mismatch", "unread") else 0)
    if case == "unread":
        line, = capsys.readouterr().err.splitlines()
        assert all(part in line for part in (remote, ref, "unread", tip, "no route to host"))
    expected_refs = {} if case == "unset" else {ref: other if case == "failed" else tip}
    assert git.refs(remote) == expected_refs
    path = team.dir / "landed.log"
    if case == "unset":
        assert not ports.files.exists(path)
        return
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 1 and isinstance(rows[0]["time"], str)
    expected = {"time": rows[0]["time"], "heads_push": case, "remote": remote, "ref": ref,
                "commit": tip, "read_back": {"pushed": tip, "failed": other, "mismatch": base, "unread": None}[case]}
    if case == "failed":
        expected["error"] = "not a fast-forward"
    if case == "unread":
        expected.update(heads_push="failed", error="no route\n  to host")
    assert rows[0] == expected


@pytest.mark.parametrize("case", ["latest", "failed", "nothing-published", "unset", "other-seat"])
def test_cmd_heads_push(landing_case, case):
    ports, team = landing_case
    git, repo, remote = ports.git_history, str(team.repo), "/remote"
    ref = "refs/heads/develop-2.x"
    git.init(repo)
    git.init(remote)
    first = git.commit(repo, "first", allow_empty=True)
    latest = git.commit(repo, "latest", allow_empty=True)
    other = git.commit_tree(repo, git.write_tree(repo), (first,), "other")
    git.update_ref(repo, ref, other)
    team.m["base"] = "develop-2.x"
    if case != "unset":
        team.m["heads_remote"] = remote
    if case != "nothing-published":
        ports.files.write_text(team.dir / PUBLISHED_FILE,
                               json.dumps({"commit": first}) + "\n" + json.dumps({"commit": latest}) + "\n")
    if case == "failed":
        git.push_ref(repo, remote, ref, other)
    ports.history.wuji = Mock(wraps=ports.history.wuji)
    if case == "other-seat":
        ports.env["CODETEAM_SESSION"] = "someone"
    if case == "latest":
        cmd_heads_push(ports, team, SimpleNamespace())
    else:
        with pytest.raises(SystemExit) as stopped:
            cmd_heads_push(ports, team, SimpleNamespace())
        assert stopped.value.code == (7 if case == "failed" else 5)
    assert git.refs(remote) == (
        {ref: latest} if case == "latest" else {ref: other} if case == "failed" else {})
    assert not ports.proc.processes
    assert ports.history.wuji.mock_calls == []

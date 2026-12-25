# codechi:test zit
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.model.errors import GitError
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("case", [
    "empty", "ancestor", "same", "unknown", "diverged", "replay-absent", "replay-ancestor",
    "replay-diverged", "replay-same", "replay-unknown", "no-merge-base", "named-base",
    "canonical-priority", "checkpoint", "unset", "refused", "mismatch",
])
def test_push_to_remote(case):
    from dan.landing.folders.remote_push import push_to_remote

    ports = folder_case()
    team = RequestTeam(ports)
    git = ports.git_history
    repo, remote = str(team.repo), "/remote"
    git.init(repo)
    git.init(remote)
    base = git.commit(repo, "base", allow_empty=True)
    commit = git.commit(repo, "tip", allow_empty=True)
    zone_ref = "refs/heads/zone/2.x/app"
    replay_ref = f"refs/heads/zone-replay/2.x/app/{base}"
    checkpoint = f"refs/heads/checkpoint/2.x/app/19700101T000140Z-{commit[:12]}"
    team.m["land"] = {"zone_remote": remote}
    git.update_ref(repo, "refs/heads/main", base)
    if case == "named-base":
        team.m["base"] = "release"
        git.update_ref(repo, "refs/heads/release", base)
        git.update_ref(repo, "refs/heads/main", git.commit_tree(repo, git.write_tree(repo), (), "unrelated main"))
    if case == "no-merge-base":
        git.update_ref(repo, "refs/heads/main", git.commit_tree(repo, git.write_tree(repo), (), "unrelated main"))
    other = git.commit_tree(repo, git.write_tree(repo), (base,), "other")
    if case in ("ancestor", "same", "canonical-priority", "checkpoint"):
        git.push_ref(repo, remote, zone_ref, commit if case == "same" else base)
    elif case in ("diverged", "replay-absent", "replay-ancestor", "replay-diverged", "replay-same",
                  "replay-unknown", "no-merge-base", "named-base"):
        git.push_ref(repo, remote, zone_ref, other)
    elif case == "unknown":
        remote_only = git.commit(remote, "remote only", allow_empty=True)
        git.update_ref(remote, zone_ref, remote_only)
    if case in ("replay-ancestor", "replay-diverged", "replay-same", "canonical-priority", "checkpoint"):
        existing = {"replay-ancestor": base, "replay-diverged": other,
                    "replay-same": commit, "canonical-priority": other, "checkpoint": other}[case]
        git.push_ref(repo, remote, replay_ref, existing)
    elif case == "replay-unknown":
        remote_only = git.commit(remote, "remote only", allow_empty=True)
        git.update_ref(remote, replay_ref, remote_only)
    before = git.refs(remote, (zone_ref, replay_ref))
    if case == "unset":
        team.m["land"].pop("zone_remote")
    elif case == "refused":
        team.m["land"]["zone_remote"] = "/missing"
    elif case == "mismatch":
        read = git.remote_refs
        calls = 0

        def remote_refs(*args, _read=read, **kwargs):
            nonlocal calls
            calls += 1
            return _read(*args, **kwargs) if calls == 1 else {zone_ref: base}

        git.remote_refs = remote_refs
    events = []
    read = git.remote_refs
    push_ref = git.push_ref

    def observe_read(*args, **kwargs):
        events.append("read")
        return read(*args, **kwargs)

    def observe_push(*args, **kwargs):
        events.append("push")
        return push_ref(*args, **kwargs)

    git.remote_refs = observe_read
    push = Mock(side_effect=observe_push)
    git.push_ref = push
    if case in ("unset", "refused", "mismatch"):
        with pytest.raises(GitError):
            push_to_remote(ports, team, "app", commit, to_zone=True)
        if case != "mismatch":
            assert git.refs(remote, (zone_ref,)) == {}
        return
    if case in ("replay-diverged", "replay-unknown", "no-merge-base", "checkpoint"):
        ref = checkpoint
    elif case in ("unknown", "diverged", "replay-absent", "replay-ancestor", "replay-same", "named-base"):
        ref = replay_ref
    else:
        ref = zone_ref
    assert push_to_remote(ports, team, "app", commit, to_zone=case != "checkpoint") == (ref, commit)
    assert events and events[-1] == "read"
    assert git.remote_refs(repo, remote, (ref,)) == {ref: commit}
    after = git.refs(remote, (zone_ref, replay_ref))
    for unchanged in ({zone_ref, replay_ref} - {ref}):
        assert after.get(unchanged) == before.get(unchanged)
    if case in ("same", "replay-same"):
        push.assert_not_called()
    else:
        assert push.call_count == 1
        assert not push.call_args.kwargs.get("force", False)

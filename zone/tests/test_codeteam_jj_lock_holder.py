# codechi:test zit
"""Holder records for the history locks."""

import json
from contextlib import nullcontext

import pytest


def _assert_record(text, before, after):
    assert text.endswith("\n")
    record, end = json.JSONDecoder().raw_decode(text)
    assert end == len(text) - 1
    assert set(record) == {"pid", "command", "since"}
    assert record["pid"] == 123
    assert record["command"] == "codeteam-land join 'wo x'"
    assert type(record["since"]) is int
    assert before <= record["since"] <= after


@pytest.mark.parametrize("old_text", [
    pytest.param("", id="empty"),
    pytest.param("x" * 500, id="older-longer"),
])
def test_exclusive(flow, tmp_path, old_text):
    path = tmp_path / "lock"
    flow.files.write_text(path, old_text)
    before = int(flow.clock.now())
    with flow.exclusive(path):
        text = flow.files.read_text(path)
    after = int(flow.clock.now())
    assert flow.files.exists(path)
    assert flow.files.read_text(path) == ""
    _assert_record(text, before, after)


@pytest.mark.parametrize("held", [
    pytest.param(False, id="free"),
    pytest.param(True, id="held"),
])
def test_try_exclusive(flow, tmp_path, held):
    path = tmp_path / "lock"
    before = int(flow.clock.now())
    with flow.exclusive(path) if held else nullcontext():
        holder = flow.files.read_bytes(path) if held else None
        with flow.try_exclusive(path) as taken:
            assert taken is (not held)
            if held:
                assert flow.files.read_bytes(path) == holder
            else:
                text = flow.files.read_text(path)
        if held:
            assert flow.files.read_bytes(path) == holder
            text = holder.decode()
        else:
            assert flow.files.exists(path)
            assert flow.files.read_text(path) == ""
    after = int(flow.clock.now())
    assert flow.files.exists(path)
    assert flow.files.read_text(path) == ""
    _assert_record(text, before, after)


@pytest.mark.parametrize("linked", [False, True], ids=["main", "worktree"])
def test_zit_lock_excludes_other_holders(flow, tmp_path, linked):
    repo = tmp_path
    if linked:
        repo = tmp_path / "linked"
        flow.git.commit(str(tmp_path), "seed", allow_empty=True)
        flow.git.add_worktree(str(tmp_path), str(repo), "main", branch="topic")
        flow.files.ensure_folder(repo)
        flow.files.write_text(repo / ".git", "gitdir: elsewhere")
    lock = tmp_path / ".git/codeteam-zit-team%2Fzone-a.lock"
    with flow.zit_lock(repo, "team/zone-a"):
        assert flow.files.lock(lock, timeout=0) is None
    token = flow.files.lock(lock, timeout=0)
    assert token is not None
    flow.files.unlock(token)

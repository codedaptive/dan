# codechi:test rit
"""Patrol-adjacent filesystem rules on a private in-memory team."""
import json
from pathlib import Path

import pytest
from dan.team.first_prompt import first_prompt
from dan.team.own_work_tree import own_work_tree
from dan.team.resume_turn import read_resume_turn, update_resume_turn


def test_turn_is_exclusive_and_a_failed_change_preserves_the_record(team_inputs, tmp_path):
    _, _, ports = team_inputs(tmp_path)
    path = tmp_path / "turn/record.json"
    files = ports.files
    assert update_resume_turn(files, path, lambda _: {"at": 17}) == {"at": 17}
    old = files.info(path)
    assert old.mode == 0o600

    def crash(record):
        assert record == {"at": 17}
        assert files.lock(path.with_name("record.json.lock"), timeout=0) is None
        raise ValueError("failed change")

    with pytest.raises(ValueError, match="failed change"):
        update_resume_turn(files, path, crash)
    assert update_resume_turn(files, path, lambda _: None) is None
    assert files.info(path).inode == old.inode
    assert read_resume_turn(files, path) == {"at": 17}
    assert update_resume_turn(files, path, lambda _: {}) == {}
    assert files.info(path).inode != old.inode


def test_first_prompt_reads_physical_records(team_inputs, tmp_path):
    _, _, ports = team_inputs(tmp_path)
    path = tmp_path / "agent.jsonl"
    line = json.dumps({"type": "user", "message": {"content": "one\u2028two"}}, ensure_ascii=False)
    ports.files.write_text(path, "bad\n" + line + "\n")
    assert first_prompt(ports.files, path) == "one\u2028two"


@pytest.mark.parametrize("case,expected", [("old-before-tail", "new"), ("old-inside-tail", "old")])
def test_first_prompt_reads_the_tail_window(team_inputs, tmp_path, case, expected):
    _, _, ports = team_inputs(tmp_path)
    path = tmp_path / "agent.jsonl"
    line = ('{"type":"user","message":{"content":"old"}}\n'
            + '{"type":"assistant"}\n' * (190_477 if case == "old-before-tail" else 185_000)
            + '{"type":"user","message":{"content":"new"}}')
    ports.files.write_text(path, "bad\n" + line + "\n")
    assert first_prompt(ports.files, path) == expected


def test_worktree_must_be_its_own_root(patrol_inputs):
    root = Path("/work")
    ports = patrol_inputs(root / "child")
    ports.git.init(str(root))
    assert own_work_tree(ports.git, ports.files, root)
    assert not own_work_tree(ports.git, ports.files, root / "child")
    assert not own_work_tree(ports.git, ports.files, Path("/missing"))


def test_landing_settings():
    from types import SimpleNamespace

    from dan.manifest.landing import land_v55, landing, landing_branch

    team = SimpleNamespace(m={})
    assert not landing(team) and not land_v55(team)
    assert landing_branch(team) == "landing"
    team.m["land"] = {"enabled": True, "v55": "true", "landing": "staging"}
    assert landing(team) and not land_v55(team)
    assert landing_branch(team) == "staging"
    team.m["land"]["v55"] = True
    assert land_v55(team)

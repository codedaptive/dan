# codechi:test zut
"""Accepting an external publish and handing off its subsequent documentation work."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.landing.documents import queue
from dan.landing.land_files import POSITIONS_FILE
from dan.landing.positions import accept
from dan.landing.validation.loops import restart_repo_loops
from dan.model.process import Result
from dan.testing.validation import validation_inputs
from dan.testing.landing_folders import memory


@pytest.mark.parametrize(
    "recorded,git_output,expected,matches_position",
    [
        ("03d3b0b38", "03d3b0b383105fe705c2308ddaf258f23b52e61f\n",
         "03d3b0b383105fe705c2308ddaf258f23b52e61f", True),
        ("aabbccdde", "aabbccdde0112233445566778899aabbccddeeff\n",
         "aabbccdde0112233445566778899aabbccddeeff", False),
        ("03d3b0b383105fe705c2308ddaf258f23b52e61f\n", "03d3b0b383105fe705c2308ddaf258f23b52e61f\n",
         "03d3b0b383105fe705c2308ddaf258f23b52e61f", True),
    ],
    ids=["same-commit-short", "different-commit", "recorded-whitespace"],
)
def test_recorded_base_resolves_to_full_commit(recorded, git_output, expected, matches_position):
    from dan.landing.positions.recorded_base import recorded_base

    ports = memory()
    team = SimpleNamespace(dir=ports.here.parent, repo=ports.here.parent, m={"base": "release"})
    ports.files.write_text(team.dir / POSITIONS_FILE, json.dumps({"refs": {"refs/heads/release": recorded}}))
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, git_output.encode()))
    result = recorded_base(ports, team)
    assert result == expected
    assert (result == "03d3b0b383105fe705c2308ddaf258f23b52e61f") is matches_position
    argv = next(iter(ports.proc.processes.values())).invocation.argv
    assert "rev-parse" in argv
    assert f"{recorded.strip()}^{{commit}}" in argv


@pytest.mark.parametrize("publish", [True, False], ids=["base-moved", "integration-only"])
def test_accept_closes_only_newly_published_changes(monkeypatch, publish):
    ports = memory()
    team = SimpleNamespace(dir=ports.here.parent, repo=ports.here.parent, root=ports.here.parent, m={})
    old = {"refs/heads/main": "base", "refs/heads/integration": "base"}
    current = {"refs/heads/main": "landed" if publish else "base", "refs/heads/integration": "landed"}
    row = dict(change_id="change", zone="a", commit="landed", landed="landed")
    rec = dict(change_id="change", zone="a", commit="squash", position="landed")
    ports.git_history = Mock()
    ports.git_history.resolve.return_value = "base"
    ports.git_history.refs.return_value = {}
    ports.published_row = Mock(return_value=row)
    ports.output, ports.close_published_fixes = Mock(), Mock()
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, b"a/file.py\n"))
    ports.docs_queue = Mock()
    commits = Mock(return_value=["landed", "duplicate"])
    monkeypatch.setattr(accept, "_first_parent_line", commits)
    monkeypatch.setattr(accept, "landed_squash", Mock(return_value=rec))
    path = team.dir / "v55-published.jsonl"
    for _ in range(2):
        accept.accepted_publications(ports, team, old, current)
    if not publish:
        commits.assert_not_called()
        assert not ports.files.exists(path)
        ports.close_published_fixes.assert_not_called()
        ports.output.assert_not_called()
        return
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [row]
    ports.published_row.assert_called_once_with({**rec, "changed": ["a/file.py"]}, "landed", team.repo)
    ports.close_published_fixes.assert_called_once_with(team, "change", "landed", "squash")
    ports.output.assert_called_once_with("published change to main at landed (accept-positions)")


@pytest.mark.parametrize("merge", [False, True])
def test_published_squash_uses_own_or_second_parent_trailers(merge):
    ports = memory()
    header = (["base"], ["Wuji-Change-Id: A", "Wuji-Zone: app"])
    ports.commit_header = Mock(side_effect=[(["base", "squash"], ["land A (app)"]), header] if merge else [header])
    assert accept.landed_squash(ports, ports.here, "tip") == {
        "change_id": "A", "zone": "app", "commit": "squash" if merge else "tip", "position": "tip",
    }


def test_docs_publish_skips_own_work_and_preserves_request_order(monkeypatch):
    ports = memory()
    team = SimpleNamespace(root=ports.here.parent)
    docs = Mock()
    ports.docs_queue = lambda: docs
    own = Mock(side_effect=[False, True])
    monkeypatch.setattr(queue, "docs_seat_commit", own)
    for name, row in [("first", {"wos": ["b", "a"], "landed": "first-landed"}),
                      ("docs", {"wos": ["d"]}), ("last", {"landed": "last-squash"})]:
        rec = dict(change_id=name, commit=name + "-squash", changed=[name + ".py"])
        queue.queue_docs_job(ports, team, rec, "target", row, team.root)
    assert docs.append_docs_job.call_args_list == [
        call(team.root, "first", "first-landed", ["b", "a"], ["first.py"]),
        call(team.root, "last", "last-squash", [], ["last.py"]),
    ]
    assert docs.record_docs_landed.call_args_list == [call(team.root, "docs", "target")]
    assert own.call_count == 2


@pytest.mark.parametrize("job", [None, {"id": 1, "squash": ["A"], "requests": ["r1"], "files": ["a"]}])
def test_docs_next_prints_json_for_job_or_empty_queue(job):
    ports = memory()
    team = SimpleNamespace(root=ports.here.parent)
    docs = Mock()
    docs.docs_next.return_value = job
    ports.docs_queue, ports.output = lambda: docs, Mock()
    queue.cmd_docs_next(ports, team, None)
    docs.docs_next.assert_called_once_with(team.root)
    ports.output.assert_called_once_with(json.dumps(job))


@pytest.mark.parametrize("unknown", [True, False])
def test_docs_done_refuses_unknown_ids(unknown, capsys):
    ports = memory()
    team = SimpleNamespace(root=ports.here.parent)
    docs = Mock()
    ports.docs_queue = lambda: docs
    if unknown:
        docs.docs_done.side_effect = ValueError("no job 99")
        with pytest.raises(SystemExit) as failure:
            queue.cmd_docs_done(ports, team, SimpleNamespace(id=99))
        assert failure.value.code == 5
        assert capsys.readouterr().err == "docs-done refused: no job 99\n"
    else:
        queue.cmd_docs_done(ports, team, SimpleNamespace(id=1))
    docs.docs_done.assert_called_once_with(team.root, 99 if unknown else 1)


def test_restart_repo_loops_where_loop_runs():
    rows = [
        ("live_checkout", 501, Path("/checkout/v2/bin/codeteam2"), 0),
        ("old_checkout", 502, Path("/old/v2/bin/codeteam2"), 1),
    ]
    failed = []
    for row_id, pid, program, expected in rows:
        try:
            ports = validation_inputs()
            root = ports.root / "team-root"
            team = SimpleNamespace(repo=Path("/x"), root=root, manifest=Path("/m/a.toml"),
                                   m={"worktree_root": str(root)}, notify=Mock(), c=lambda *_: "Skippy")
            ports.team = lambda manifest, create=False: team
            ports.proc.programs["loop"] = lambda invocation: (60, Result(0))
            spawned = ports.proc.spawn_detached(["loop"])
            ports.proc.processes[pid] = ports.proc.processes.pop(spawned)
            listing = f"  {pid} python3 {program} run /m/a.toml\n"
            ports.proc.programs["ps"] = lambda invocation: (0, Result(0, listing.encode()))
            ports.proc.programs[str(ports.root / "v2/bin/codeteam2")] = lambda invocation: (0, Result(0))
            restart_repo_loops(ports, team, "0123456789abcdef")
            notes = [item.args[2] for item in team.notify.call_args_list
                     if item.args[2].startswith("codeteam2 loops not restarted")]
            assert len(notes) == expected
            assert all("ps listed no codeteam2 run loop" in note for note in notes)
        except Exception as exc:
            failed.append(row_id)
            print(f"  FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"

# codechi:test zit
"""Guard, bisect, approval and documentation records use the same in-memory files."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.approval.records import approval_record
from dan.landing.bisect import probes, search
from dan.landing.documents import names, queue, squash
from dan.landing.folders.index import index_root, seed_folder
from dan.landing.positions import guard
from dan.model.process import Result
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


def test_guard_notification_once_and_recovery(ports, tmp_path, monkeypatch):
    team = SimpleNamespace(m={}, dir=tmp_path, v55=True, manifest="x", notify=Mock(), c=lambda key, default: default)
    ports.now = lambda: "now"
    ports.save_record = lambda path, row: ports.files.write_text(path, json.dumps(row))
    current = {"base": "A"}
    monkeypatch.setattr(guard, "current_positions", lambda deps, team: current.copy())
    assert not guard.positions_hold(ports, team)
    current["base"] = "B"
    assert guard.positions_hold(ports, team)
    assert guard.positions_hold(ports, team)
    team.notify.assert_called_once()
    current["base"] = "A"
    assert not guard.positions_hold(ports, team)
    assert not ports.files.exists(tmp_path / "v55-stopped.json")


def test_approval_supersedes_newer_timestamp(ports, tmp_path):
    folder = tmp_path / "approvals"
    ports.files.ensure_folder(folder)
    for name, approved, previous in [("A", "2025-02-02", None), ("B", "2025-01-01", "A")]:
        ports.files.write_text(
            folder / f"{name}.json", json.dumps(dict(commit_id=name, zone="z", approved=approved, previous=previous))
        )
    ports.files.write_text(folder / "bad.json", "{")
    assert approval_record(ports, SimpleNamespace(m={}, dir=tmp_path), "z")["commit_id"] == "B"


@pytest.mark.parametrize("result,expected", [("broken", (None, None)), ("fail", (True, None)), ("pass", (False, None))])
def test_bisect_log_is_separate(ports, tmp_path, monkeypatch, result, expected):
    ports.now = lambda: "now"
    monkeypatch.setattr(probes, "bisect_probe", lambda *args, **kwargs: ({"result": result}, {"x"}))
    assert probes.bisect_step(ports, SimpleNamespace(m={}, dir=tmp_path), {}, "A", "C", "B", {"x"}) == expected
    assert json.loads(ports.files.read_text(tmp_path / "v55-bisect.jsonl")) == {
        "time": "now",
        "failed": "C",
        "from": "A",
        "commit": "B",
        "result": result,
        "failing": ["x"],
    }
    assert not ports.files.exists(tmp_path / "validation-results.jsonl")


def test_bisect_confirms_suspect(ports, monkeypatch):
    step = Mock(side_effect=[(True, None), (False, None)])
    monkeypatch.setattr(search, "bisect_step", step)
    assert search.bisect_published(ports, SimpleNamespace(m={}), {}, "A", ["B", "C"], {"x"}) == (None, "B passed when run again: flaky")
    assert step.call_args.kwargs == {"confirm": True}


def test_stamp_retry_and_retired_number(ports, tmp_path):
    team = SimpleNamespace(m={}, dir=tmp_path)
    ports.files.ensure_folder(tmp_path / "wo")
    stamp = names.stamp_name(ports, team, "abcdef", True)
    assert stamp.endswith("-1")
    assert names.stamp_name(ports, team, "abcdef") == stamp
    ports.files.write_text(tmp_path / "wo" / "v2-reland-z-1.retired.json", "{}")
    assert names.reland_name(ports, team, "z", "original") == "v2-reland-z-2"


def test_docs_verdict_and_source(ports, tmp_path, capsys):
    ports.files.ensure_folder(tmp_path / "land")
    ports.files.write_text(tmp_path / "land/docs-review.jsonl", '{"verdict":"FIX"}\n?\n{"verdict":"GOOD"}\n')
    queue.cmd_docs_review_count(ports, SimpleNamespace(root=tmp_path), None)
    assert capsys.readouterr().out == "docs-review 2: GOOD 1, FIX 1\n"
    assert squash.squash_source(["a", "b"], ["Wuji-Squash-Of: c"]) == "c"
    assert squash.squash_source(["a", "b"], []) == "b"
    with pytest.raises(ValueError):
        squash.squash_source(["a"], [])


@pytest.mark.parametrize("corrupt", [True, False])
def test_seed_stages_every_database_before_publishing(ports, tmp_path, corrupt):
    source, folder = tmp_path / ".ccting", tmp_path / "request"
    ports.files.ensure_folder(source)
    ports.files.ensure_folder(folder)
    team = SimpleNamespace(m={}, repo=tmp_path, c=lambda key, default: default)
    image = b"SQLite format 3\0data"
    ports.files.write(source / "secondary.db", image)
    ports.files.write(source / "ccting.db", b"bad" if corrupt else image)
    ports.files.write_text(source / ".gitignore", "*.db")
    seed_folder(ports, team, folder)
    target = folder / ".ccting"
    assert sorted(ports.files.list_folder(target)) == ([] if corrupt else [".gitignore", "ccting.db", "secondary.db"])
    assert not ports.proc.processes


@pytest.mark.parametrize("wait", [True, False])
def test_init_only_when_missing(ports, tmp_path, wait):
    ports.which, ports.ting = lambda binary: binary, "ting"
    ports.proc.programs["ting"] = lambda request: (2, Result(0))
    team = SimpleNamespace(m={}, repo=tmp_path, c=lambda key, default: default)
    seed_folder(ports, team, tmp_path, wait)
    (child,) = ports.proc.processes.values()
    assert child.invocation.argv == ("ting", "init", str(tmp_path))
    assert child.invocation.new_session
    assert ports.clock.monotonic() == (2 if wait else 0)
    ports.files.ensure_folder(tmp_path / ".ccting")
    ports.files.write(tmp_path / ".ccting/ccting.db", b"existing")
    seed_folder(ports, team, tmp_path)
    assert len(ports.proc.processes) == 1


def test_dangling_graph_link_is_present(ports, tmp_path):
    ports.files.symlink(tmp_path / ".codegraph", "missing")
    assert index_root(ports, SimpleNamespace(m={}, repo="other"), tmp_path) == tmp_path


def test_seed_does_not_recreate_a_removed_worktree(ports, tmp_path):
    source = tmp_path / ".ccting"
    ports.files.ensure_folder(source)
    ports.files.write(source / "ccting.db", b"SQLite format 3\0data")
    team = SimpleNamespace(m={}, repo=tmp_path, c=lambda key, default: default)
    seed_folder(ports, team, tmp_path / "gone")
    assert not ports.files.exists(tmp_path / "gone")
    assert not ports.proc.processes


def test_command_text_preserves_newlines_exit_and_decoding_errors(ports, tmp_path):
    ports.proc.programs["check"] = lambda request: (0, Result(4, b"one\rtwo\r\n", b"note\r"))
    result = ports.run_tool(["check"], cwd=tmp_path)
    assert result == (["check"], 4, "one\ntwo\n", "note\n")
    (child,) = ports.proc.processes.values()
    assert child.invocation.cwd == str(tmp_path)
    ports.proc.programs["bad"] = lambda request: (0, Result(0, b"\xff"))
    with pytest.raises(UnicodeDecodeError):
        ports.run_tool(["bad"])


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, probes, 'check_at', 'now', 'validation_rows')
    isolate(monkeypatch, search, 'validation_rows')
    isolate(monkeypatch, queue, 'git')
    isolate(monkeypatch, squash, 'jj_failures', 'require_v55')
    isolate(monkeypatch, guard, 'git', 'now', 'save_record')

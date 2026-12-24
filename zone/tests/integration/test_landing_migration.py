# codechi:test zit
"""Moves from exchange must preserve unpushed work and already checked-out branches."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.landing.v2_move import inventory, migrate
from dan.testing.landing_review import review_case


@pytest.fixture
def layout(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    team.zones = {"B": ["B"]}
    ports.home = shared_files.home
    team.root = ports.home / "devlop" / "team-demo"
    kinds = {key: [] for key in ("request", "lane", "integration", "exchange", "other")}
    monkeypatch.setattr(migrate, "v2_layout", Mock(return_value=("exchange", "lane/", kinds, ["A", "B"])))
    return team, ports, kinds


@pytest.mark.parametrize("case", ["red", "unchecked", "missing", "checked-out", "race", "docs", "pass",
                                  "red-new-log", "red-old-log", "red-both-log", "red-no-log"])
def test_adopt_requires_proof_and_a_lossless_swap(layout, monkeypatch, case, capsys):
    team, ports, kinds = layout
    ports.files.ensure_folder(team.repo)
    marker = team.repo / "codeteam-adopt"
    if case == "checked-out":
        kinds["integration"].append({"path": "/busy"})
    logs = {"red-new-log": {"new": "x"}, "red-old-log": {"old": "x"}, "red-both-log": {"new": "x", "old": "y"},
            "red-no-log": {}}
    if case in logs:
        folders = {"new": team.root / "creator" / "land-check-logs", "old": ports.home / "land-check-logs"}
        for kept, test in logs[case].items():
            ports.files.ensure_folder(folders[kept])
            ports.files.write_text(folders[kept] / "tip.log", f" FAIL  src/{test}.test.ts\n")
        proof = [dict(hash="tip", result="fail", tail="last line")]
    else:
        proof = [] if case == "red" else [dict(hash="prev" if case == "docs" else "tip", result="pass")]
    monkeypatch.setattr(migrate, "results", Mock(return_value=proof))
    monkeypatch.setattr(migrate, "Lock", lambda *_: nullcontext())
    record = Mock()
    monkeypatch.setattr(migrate, "record_positions", record)
    reads = {"--git-common-dir": str(team.repo), "exchange": "tip", "refs/heads/integration": "old",
             "tip..old": "extra" if case == "missing" else "", "tip..main": "", "tip^{tree}": "tree",
             "extra": "extra unpushed", "tip": "guide.md"}
    monkeypatch.setattr(migrate, "out", lambda p, repo, *words: reads[words[-1]])

    def git(p, repo, command, *words, check):
        assert not check
        if command == "update-ref":
            assert words == ("refs/heads/integration", "tip", "old")
            assert ports.files.read_text(marker) == "tip\n"
        return SimpleNamespace(returncode=int(case == "race"), stderr="changed", stdout="different")

    write = Mock(side_effect=git)
    monkeypatch.setattr(migrate, "git", write)
    known = ["src/x.test.ts"] if case in logs else []
    adopts = ("docs", "pass", "red-new-log", "red-old-log", "red-both-log")
    args = SimpleNamespace(step="adopt", force_unchecked=case == "unchecked", known_failing=known, reason="move")
    if case in adopts:
        migrate.cmd_migrate(ports, team, args)
        record.assert_called_once_with(ports, team, {"refs/heads/integration": "tip"}, "migrate-adopt")
        if known:
            assert not ports.files.exists(team.dir / "green")
            assert team.log.call_args.args[0]["known_failing"] == known
        else:
            assert ports.files.read_text(team.dir / "green") == "tip\n"
        assert team.log.call_args.args[0]["checked"] is True
    else:
        with pytest.raises(SystemExit) as exc:
            migrate.cmd_migrate(ports, team, args)
        assert exc.value.code == 5
        assert {"red": "no passing validation", "red-no-log": "no passing validation", "unchecked": "dry run only", "missing": "extra unpushed",
                "checked-out": "checked out in /busy", "race": "nothing was adopted"}[case] in capsys.readouterr().err
        team.log.assert_not_called()
        record.assert_not_called()
        assert not ports.files.exists(team.dir / "green")
    assert not ports.files.exists(marker)
    assert [c.args[2] for c in write.call_args_list if c.args[2] == "update-ref"] == (
        ["update-ref"] if case in (*adopts, "race") else [])


def test_registers_only_outstanding_requests_once(layout, monkeypatch):
    team, ports, kinds = layout
    kinds["request"] = [dict(path=f"/tree/{name}", zone="B", branch=name) for name in ("done", "dirty", "ahead")]
    monkeypatch.setattr(migrate, "unpushed", lambda p, t, base, branch: branch == "ahead")
    monkeypatch.setattr(migrate, "out", lambda p, tree, op, *args: (
        "dirty" if op == "status" and tree == "/tree/dirty" else "" if op == "status" else "base"))
    for _ in range(2):
        migrate.cmd_migrate(ports, team, SimpleNamespace(step="requests"))
    assert not ports.files.exists(team.wo_file("done"))
    for name in ("dirty", "ahead"):
        assert team.wo(name) == dict(wo=name, zone="B", tree=f"/tree/{name}", branch=name, cut=ports.now(),
                                    migrated="v2 request worktree", base="base")


def test_only_unpushed_lanes_become_orders(layout, monkeypatch):
    team, ports, _ = layout
    monkeypatch.setattr(migrate, "unpushed", lambda p, t, ex, branch: branch == "lane/B")
    monkeypatch.setattr(migrate, "out", Mock(return_value="tip"))
    monkeypatch.setattr(migrate, "wo_cut_git", lambda p, t, z, wo: t.save_wo(dict(wo=wo, zone=z, tree="/cut")))
    merge = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(migrate, "git", merge)
    for _ in range(2):
        with pytest.raises(SystemExit) as result:
            migrate.cmd_migrate(ports, team, SimpleNamespace(step="lanes"))
        assert result.value.code == 0
    merge.assert_called_once_with(ports, "/cut", "merge", "--no-edit", "-q", "lane/B", check=False)
    assert team.wo("v2-B")["migrated"] == "v2 lane"
    assert not ports.files.exists(team.wo_file("v2-A"))


def test_stashes_are_archived_in_list_order(layout, monkeypatch):
    team, ports, _ = layout
    git = Mock()
    monkeypatch.setattr(inventory, "out", Mock(return_value="first\nsecond\n"))
    monkeypatch.setattr(inventory, "git", git)
    assert inventory.archive_stashes(ports, team) == 2
    assert git.call_args_list == [call(ports, team.repo, "update-ref", f"refs/archive/v2/stash/{i}", sha)
                                  for i, sha in enumerate(["first", "second"])]


def test_retire_archives_before_removing_only_clean_selected_trees(layout, monkeypatch):
    team, ports, kinds = layout
    kinds.update(lane=[{"path": "/clean"}, {"path": "/dirty"}], integration=[{"path": "/busy"}])
    events = []
    monkeypatch.setattr(migrate, "archive_stashes", lambda *_: events.append("archive") or 2)
    monkeypatch.setattr(migrate, "out", lambda p, path, *args: "modified" if path == "/dirty" else "")
    monkeypatch.setattr(migrate, "git", lambda p, repo, *args, **kwargs: events.append(args))
    with pytest.raises(SystemExit) as result:
        migrate.cmd_migrate(ports, team, SimpleNamespace(step="retire", only=["lane"]))
    assert result.value.code == 5
    assert events == ["archive", ("worktree", "remove", "--force", "/clean"),
                      *(("update-ref", f"refs/archive/v2/{name}", name) for name in ("exchange", "lane/A", "lane/B"))]

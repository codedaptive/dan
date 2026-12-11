"""Contract examples for the ccwuji seams on the history facade."""
import contextlib
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("outcome,present,expected,failure", [
    pytest.param("joined", True, layer.JoinResult("joined", {}), None, id="joined-present"),
    pytest.param("joined", False, layer.JoinResult("joined", {}), None, id="joined-absent"),
    pytest.param("rebased", True, layer.JoinResult("moved", {}), None, id="rebased-present"),
    pytest.param("rebased", False, layer.JoinResult("moved", {}), None, id="rebased-absent"),
    pytest.param("conflicted", True, layer.JoinResult("conflicted", {"commit": ("a/file",)}), None, id="conflicted"),
    pytest.param("joined", True, layer.JoinResult("joined", {}, warning="git worktree list exited 17: list failed"),
                 ("worktree", 17, "list failed"), id="list-failed"),
    pytest.param("joined", True, layer.JoinResult("joined", {}, warning="git reset exited 23: reset failed"),
                 ("reset", 23, "reset failed"), id="reset-failed"),
    pytest.param("rebased", True, layer.JoinResult("moved", {}, warning="git reset exited 23: reset failed"),
                 ("reset", 23, "reset failed"), id="rebased-reset-failed"),
])
def test_join(ccwuji_case, monkeypatch, outcome, present, expected, failure):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("join", "--with", "b", "--with", "c/r2", "--json")
    answers[args] = (1 if outcome == "conflicted" else 0, json.dumps({
        "verb": "join", "ok": outcome != "conflicted", "outcome": outcome,
        "commit": "commit", "files": ["a/file"]}))
    zone_folder = repo / "zone folder"
    listing = f"worktree {repo}\nHEAD abc\nbranch refs/heads/main\n\n"
    listing += f"worktree {zone_folder}\nHEAD def\nbranch refs/heads/{'zone/a' if present else 'other'}\n\n"
    git_calls, lock_events, reset_locked = [], [], []
    held = [False]

    @contextlib.contextmanager
    def lock(_):
        held[0] = True
        lock_events.append("enter")
        try:
            yield
        finally:
            lock_events.append("exit")
            held[0] = False

    def git(argv, **kwargs):
        git_calls.append(argv)
        if argv[3:4] == ["reset"]:
            reset_locked.append(held[0])
        if failure and argv[3] == failure[0]:
            return SimpleNamespace(returncode=failure[1], stdout=listing, stderr=f"  {failure[2]}\n")
        return SimpleNamespace(returncode=0, stdout=listing, stderr="")

    monkeypatch.setattr(layer, "subprocess", SimpleNamespace(run=git, DEVNULL=subprocess.DEVNULL))
    assert layer.join(repo, folder, "r1", "zone/a", run=run,
                      lock=lock, with_=("b", "c/r2")) == expected
    assert calls == [([layer.CCWUJI, "join", "--with", "b", "--with", "c/r2", "--json"], folder)]
    assert lock_events == ["enter", "exit"]
    list_call = ["git", "-C", str(repo), "worktree", "list", "--porcelain"]
    reset_call = ["git", "-C", str(zone_folder), "reset", "-q", "--hard", "HEAD"]
    if outcome == "conflicted":
        assert git_calls == []
    elif failure and failure[0] == "worktree":
        assert git_calls == [list_call]
    elif present:
        assert git_calls == [list_call, reset_call]
        assert reset_locked == [True]
    else:
        assert git_calls == [list_call]
        assert reset_locked == []


@pytest.mark.parametrize("partners,answer,expected", [
    (("b", "c"), {"merge": "merge1", "partners": [{"zone": "b", "tip": "b1"},
                                                      {"zone": "c", "tip": "c1"}]},
     ("merge1", (("b", "b1"), ("c", "c1")))),
    ((), {}, (None, ())),
])
def test_refresh_with(ccwuji_case, partners, answer, expected):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "zone"
    folder.mkdir()
    args = (("folder", "refresh", str(folder), "--with", "b", "--with", "c", "--json", "--actor", "codeteam-land")
            if partners else ("folder", "refresh", str(folder), "--json", "--actor", "codeteam-land"))
    answers[args] = (0, json.dumps({"verb": "folder", "ok": True, **answer}))
    assert layer.refresh_with(folder, partners, run=run) == expected
    assert calls == [([layer.CCWUJI, *args], folder)]


@pytest.mark.parametrize("outcome", ["released", "not-on-partners", "refused"])
def test_release_folder(ccwuji_case, outcome):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("folder", "release", str(folder), "--json", "--actor", "codeteam-land")
    answer = {"verb": "folder", "ok": outcome != "refused", "outcome": outcome, "files": ["a/file"]}
    answers[args] = (3 if outcome == "refused" else 0, json.dumps(answer))
    if outcome == "refused":
        with pytest.raises(layer.JjError) as caught:
            layer.release_folder(folder, run=run)
        assert caught.value.answer == answer
    else:
        assert layer.release_folder(folder, run=run) == outcome
    assert calls == [([layer.CCWUJI, "folder", "release", str(folder), "--json", "--actor", "codeteam-land"], folder)]


@pytest.mark.parametrize("outcome,sparse,after,expected", [
    pytest.param("widened", True, "a\nb\n", ("b",), id="widened"),
    pytest.param("already-widened", True, "a\n", (), id="already-widened"),
    pytest.param("already-widened", False, "a\n", (), id="whole-tree"),
    pytest.param("large", True, "a\nb\nc\n", ("b", "c"), id="large-batched"),
    pytest.param("refuse-second", True, "a\n", (), id="batch-refusal"),
    pytest.param("empty", True, "a\n", (), id="empty"),
    pytest.param("wait-default", True, "a\nb\n", ("b",), id="wait_contract_default"),
    pytest.param("wait-busy", True, "a\n", (), id="wait_contract_busy"),
    pytest.param("wait-default-batched", True, "a\nb\nc\n", ("b", "c"), id="wait_contract_default_batched"),
    pytest.param("wait-false-batched", True, "a\nb\nc\n", ("b", "c"), id="wait_contract_false_batched"),
])
def test_widen_for_run(ccwuji_case, monkeypatch, outcome, sparse, after, expected):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    original = layer.codeteam_ccwuji
    waits = []

    def spy(*args, **kwargs):
        waits.append(kwargs.get("wait"))
        if outcome == "wait-busy":
            assert kwargs.get("wait") is False
        return original(*args, **kwargs)

    monkeypatch.setattr(layer, "codeteam_ccwuji", spy)
    if outcome in ("large", "refuse-second", "empty", "wait-default-batched", "wait-false-batched"):
        paths = [] if outcome == "empty" else [f"p/{i:04d}-" + "é" * 30 for i in range(3000)]
        batches = []
        answer = {"verb": "folder", "ok": False, "outcome": "refused", "lines": ["widen blocked"]}
        listings = iter(("a\n", after))

        def run_batched(argv, **kwargs):
            if argv[0] == layer.GIT:
                if argv[1:] == ["config", "--get", "core.sparseCheckout"]:
                    return SimpleNamespace(returncode=0, stdout="true\n", stderr="")
                return SimpleNamespace(returncode=0, stdout=next(listings), stderr="")
            assert argv[:4] == [layer.CCWUJI, "folder", "widen", str(folder)]
            assert argv[-3:] == ["--json", "--actor", "codeteam-land"]
            batches.append(argv[4:-3])
            refused = outcome == "refuse-second" and len(batches) == 2
            return SimpleNamespace(returncode=1 if refused else 0, stderr="", stdout=json.dumps(
                answer if refused else {"verb": "folder", "ok": True, "outcome": "widened"}))

        failure = None
        try:
            result = layer.widen_for_run(folder, paths, run=run_batched,
                                         **({"wait": False} if outcome == "wait-false-batched" else {}))
        except layer.JjError as caught:
            failure = caught
        if outcome == "refuse-second":
            assert failure is not None
            assert failure.answer == answer
            assert len(batches) == 2
            assert [p for batch in batches for p in batch] == paths[:sum(map(len, batches))]
        else:
            assert failure is None
            assert result == expected
            assert [p for batch in batches for p in batch] == paths
            assert len(batches) > 1 if paths else not batches
        assert all(sum(len(p.encode("utf-8")) + 1 for p in batch) <= 65536 for batch in batches)
        if outcome == "wait-default-batched":
            assert waits == [True, True, True, True]
        if outcome == "wait-false-batched":
            assert waits == [False, False, False, False]
        return
    args = ("folder", "widen", str(folder), "b", "c", "--json", "--actor", "codeteam-land")
    answer = ({"verb": "folder", "ok": False, "outcome": "busy",
               "lines": ["the lock /tmp/wuji/folders.lock is held by pid 1; nothing ran"]}
              if outcome == "wait-busy" else
              {"verb": "folder", "ok": True, "outcome": outcome, "paths": ["a", "b", "c"]})
    answers[args] = (4 if outcome == "wait-busy" else 0, json.dumps(answer))
    listings = iter(("a\n", after))

    def run_with_sparse(argv, **kwargs):
        if argv[0] == "/opt/homebrew/bin/git":
            calls.append((list(argv), Path(kwargs["cwd"])))
            if argv[1:] == ["config", "--get", "core.sparseCheckout"]:
                return SimpleNamespace(returncode=0 if sparse else 1, stdout="true\n" if sparse else "", stderr="")
            return SimpleNamespace(returncode=0, stdout=next(listings), stderr="")
        return run(argv, **kwargs)

    git_config = (["/opt/homebrew/bin/git", "config", "--get", "core.sparseCheckout"], folder)
    listing = (["/opt/homebrew/bin/git", "sparse-checkout", "list"], folder)
    if outcome == "wait-busy":
        with pytest.raises(layer.JjError) as caught:
            layer.widen_for_run(folder, ("b", "c"), run=run_with_sparse, wait=False)
        assert caught.value.answer == answer
        assert calls == [git_config, listing, ([layer.CCWUJI, *args], folder)]
        assert waits == [False]
    else:
        assert layer.widen_for_run(folder, ("b", "c"), run=run_with_sparse) == expected
        assert calls == [git_config, *([listing] if sparse else []), ([layer.CCWUJI, *args], folder),
                         git_config, *([listing] if sparse else [])]
        if outcome == "wait-default":
            assert waits == [True]


@pytest.mark.parametrize("outcome", ["narrowed", "already-narrowed",
                                    pytest.param("wait-default", id="wait_contract_default"),
                                    pytest.param("wait-busy", id="wait_contract_busy")])
def test_narrow_folder(ccwuji_case, monkeypatch, outcome):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    original = layer.codeteam_ccwuji
    waits = []

    def spy(*args, **kwargs):
        waits.append(kwargs.get("wait"))
        if outcome == "wait-busy":
            assert kwargs.get("wait") is False
        return original(*args, **kwargs)

    monkeypatch.setattr(layer, "codeteam_ccwuji", spy)
    args = ("folder", "narrow", str(folder), "--json", "--actor", "codeteam-land")
    answer = ({"verb": "folder", "ok": False, "outcome": "busy",
               "lines": ["the lock /tmp/wuji/folders.lock is held by pid 1; nothing ran"]}
              if outcome == "wait-busy" else
              {"verb": "folder", "ok": True, "outcome": outcome, "paths": ["a"]})
    answers[args] = (4 if outcome == "wait-busy" else 0, json.dumps(answer))
    if outcome == "wait-busy":
        with pytest.raises(layer.JjError) as caught:
            layer.narrow_folder(folder, run=run, wait=False)
        assert caught.value.answer == answer
        assert waits == [False]
    else:
        assert layer.narrow_folder(folder, run=run) == ("a",)
        if outcome == "wait-default":
            assert waits == [True]
    assert calls == [([layer.CCWUJI, "folder", "narrow", str(folder), "--json", "--actor", "codeteam-land"], folder)]


@pytest.mark.parametrize("scenario,message", [("fixed", None), ("fixed", "review fix"), ("refused", None),
                                               pytest.param("paused", None, id="paused-receipts")])
def test_fold_fix(ccwuji_case, monkeypatch, scenario, message):
    repo, calls, answers, run = ccwuji_case
    args = (("squash", "a", "--fix", "r1", "--message=review fix", "--json", "--actor", "codeteam-land")
            if message else ("squash", "a", "--fix", "r1", "--json", "--actor", "codeteam-land"))
    if scenario == "paused":
        folder = repo / "paused-zone"
        folder.mkdir()
        refusal = {"verb": "squash", "ok": False, "outcome": "zone-paused", "paused_folder": str(folder),
                   "lines": [f"zone a is paused in {folder}: after-publish left its replay onto origin conflicted",
                             "nothing was squashed"]}
        answers[args] = (3, json.dumps(refusal))
        answers[("status", "--json")] = (0, json.dumps({"verb": "status", "ok": True, "outcome": "paused",
            "paused": {"commit": "pending", "onto": "origin-oid", "files": [".jin/state"]}}))
        shows = []
        def show(argv, **kwargs):
            shows.append(argv)
            return SimpleNamespace(returncode=0, stdout=b"origin state\n", stderr=b"")
        monkeypatch.setattr(layer, "subprocess", SimpleNamespace(run=show, DEVNULL=subprocess.DEVNULL))
        count = 0
        def sequenced(argv, **kwargs):
            nonlocal count
            if argv[1:] == ["resolve", "--json", "--actor", "codeteam-land"]:
                count += 1
                if count == 1:
                    answers[tuple(argv[1:])] = (1, json.dumps({"verb": "resolve", "ok": False,
                        "outcome": "files-written", "files": [".jin/state"]}))
                else:
                    assert (folder / ".jin/state").read_bytes() == b"origin state\n"
                    answers[tuple(argv[1:])] = (0, json.dumps({"verb": "resolve", "ok": True, "outcome": "moved"}))
                    answers[args] = (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                        "change_id": "change", "commit": "commit", "zone_move": {"from": "old", "to": "new"}}))
            return run(argv, **kwargs)
        result = failure = None
        try:
            result = layer.fold_fix(repo, "zone/a", "r1", run=sequenced, lock=lambda _: contextlib.nullcontext())
        except layer.JjError as caught:
            failure = caught
        assert failure is None, str(failure)
        assert result == (layer.Squash("change", "commit", False), {"from": "old", "to": "new"})
        assert shows == [["git", "-C", str(repo), "show", "origin-oid:.jin/state"]]
        assert calls == [([layer.CCWUJI, *args], repo), ([layer.CCWUJI, "status", "--json"], folder),
                         *[([layer.CCWUJI, "resolve", "--json", "--actor", "codeteam-land"], folder)] * 2,
                         ([layer.CCWUJI, *args], repo)]
        assert (repo / ".git/codeteam-squash-zone%2Fa").read_text() == "change\n"
        assert (repo / ".git/codeteam-commit-zone%2Fa").read_text() == "change commit\n"
        return
    answer = {"verb": "squash", "ok": scenario == "fixed", "outcome": "squashed" if scenario == "fixed" else "refused",
              "change_id": "change", "commit": "commit", "zone_move": {"from": "old", "to": "new"}}
    answers[args] = (0 if scenario == "fixed" else 3, json.dumps(answer))
    lock = lambda _: contextlib.nullcontext()
    if scenario == "refused":
        with pytest.raises(layer.JjError) as caught:
            layer.fold_fix(repo, "zone/a", "r1", message=message, run=run, lock=lock)
        assert caught.value.answer == answer
        assert not (repo / ".git/codeteam-squash-zone%2Fa").exists()
        assert not (repo / ".git/codeteam-commit-zone%2Fa").exists()
    else:
        assert layer.fold_fix(repo, "zone/a", "r1", message=message, run=run, lock=lock) == (
            layer.Squash("change", "commit", False), {"from": "old", "to": "new"})
        assert (repo / ".git/codeteam-squash-zone%2Fa").read_text() == "change\n"
        assert (repo / ".git/codeteam-commit-zone%2Fa").read_text() == "change commit\n"
    assert calls == [([layer.CCWUJI, *args], repo)]


@pytest.mark.parametrize("scenario,expected", [
    ("saved", (("validation/jin", "modified"),)), ("unchanged", ()), ("refused", None),
])
def test_save_paths(ccwuji_case, scenario, expected):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("save", "save validation", "--path", "validation/jin", "--json")
    answer = {"verb": "save", "ok": scenario != "refused", "outcome": scenario,
              "saved": [{"path": "validation/jin", "change": "modified"}] if scenario == "saved" else [],
              "refused_paths": [{"path": "validation/jin", "why": "refused"}] if scenario == "refused" else []}
    answers[args] = (3 if scenario == "refused" else 0, json.dumps(answer))
    if scenario == "refused":
        with pytest.raises(layer.JjError) as caught:
            layer.save_paths(folder, ("validation/jin",), "save validation", run=run)
        assert caught.value.answer["refused_paths"] == [{"path": "validation/jin", "why": "refused"}]
    else:
        assert layer.save_paths(folder, ("validation/jin",), "save validation", run=run) == expected
    assert calls == [([layer.CCWUJI, "save", "save validation", "--path", "validation/jin", "--json"], folder)]

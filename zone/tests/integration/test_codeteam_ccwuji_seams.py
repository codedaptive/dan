# codechi:test zit
"""Contract examples for the ccwuji seams on the history facade."""
import contextlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.model.errors import JjError
from dan.model.history import (
    JoinResult,
    Squash,
)
from dan.model.release_result import ReleaseResult
from dan.paths.wuji import GIT


@pytest.mark.parametrize("outcome,present,extra,expected,failure,base", [
    pytest.param("joined", True, {}, JoinResult("joined", {}), None, None, id="joined-present"),
    pytest.param("joined", False, {}, JoinResult("joined", {}), None, None, id="joined-absent"),
    pytest.param("joined", True, {"zone_ref": "zone/a", "from": "z1", "to": "z1", "request_from": "r0"},
                 JoinResult("not-joined", {}), None, None, id="zone-joined-unmoved"),
    pytest.param("joined", True, {"zone_ref": "zone/a", "from": "z0", "to": "z1", "request_from": "r0"},
                 JoinResult("joined", {}), None, None, id="zone-joined-moved"),
    pytest.param("joined", True, {"zone_ref": "zone/a", "request_tip": "t1", "saved_commit": "t1"},
                 JoinResult("not-joined", {}), None, "t1", id="plain-tip-at-base"),
    pytest.param("joined", True, {"zone_ref": "zone/a", "request_tip": "t2", "saved_commit": "t2"},
                 JoinResult("joined", {}), None, "t1", id="plain-tip-past-base"),
    pytest.param("joined", True, {"zone_ref": "zone/a", "request_tip": "t1", "saved_commit": "t1"},
                 JoinResult("joined", {}), None, None, id="plain-no-base"),
    pytest.param("rebased", True, {}, JoinResult("moved", {}), None, None, id="rebased-present"),
    pytest.param("rebased", False, {}, JoinResult("moved", {}), None, None, id="rebased-absent"),
    pytest.param("conflicted", True, {}, JoinResult("conflicted", {"commit": ("a/file",)}), None, None,
                 id="conflicted"),
    pytest.param("joined", True, {}, JoinResult("joined", {}, warning="git worktree list exited 17: list failed"),
                 ("worktree", 17, "list failed"), None, id="list-failed"),
    pytest.param("joined", True, {}, JoinResult("joined", {}, warning="git reset exited 23: reset failed"),
                 ("reset", 23, "reset failed"), None, id="reset-failed"),
    pytest.param("rebased", True, {}, JoinResult("moved", {}, warning="git reset exited 23: reset failed"),
                 ("reset", 23, "reset failed"), None, id="rebased-reset-failed"),
])
def test_join(wire, ccwuji_case, monkeypatch, outcome, present, extra, expected, failure, base):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    wire.files.ensure_folder(folder)
    args = ("join", "--with", "b", "--with", "c/r2", "--json")
    answers[args] = (1 if outcome == "conflicted" else 0, json.dumps({
        "verb": "join", "ok": outcome != "conflicted", "outcome": outcome,
        "commit": "commit", "files": ["a/file"], **extra}))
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

    wire.checkout = git
    assert wire(run).join(repo, folder, "r1", "zone/a",
                      lock=lock, with_=("b", "c/r2"), base=base) == expected
    assert calls == [([wire.binary, "join", "--with", "b", "--with", "c/r2", "--json"], folder)]
    assert lock_events == ["enter", "exit"]
    list_call = ["git", "-C", str(repo), "worktree", "list", "--porcelain"]
    reset_call = ["git", "-C", str(zone_folder), "reset", "-q", "--hard", "HEAD"]
    if outcome == "conflicted" or expected.status == "not-joined":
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
def test_refresh_with(wire, ccwuji_case, partners, answer, expected):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "zone"
    wire.files.ensure_folder(folder)
    args = (("folder", "refresh", str(folder), "--with", "b", "--with", "c", "--json", "--actor", "codeteam-land")
            if partners else ("folder", "refresh", str(folder), "--json", "--actor", "codeteam-land"))
    answers[args] = (0, json.dumps({"verb": "folder", "ok": True, **answer}))
    assert wire(run).refresh_with(folder, partners) == expected
    assert calls == [([wire.binary, *args], folder)]


@pytest.mark.parametrize("case", [
    pytest.param({"outcome": "released", "extra": {"base": "a1b2c3", "from": "d4e5f6", "to": "789abc"},
                  "expected": ReleaseResult("released", "a1b2c3", "d4e5f6", "789abc")}, id="released"),
    pytest.param({"outcome": "not-on-partners", "extra": {},
                  "expected": ReleaseResult("not-on-partners", None, None, None)}, id="not-on-partners"),
    pytest.param({"outcome": "refused", "extra": {}}, id="refused"),
])
def test_release_folder(wire, ccwuji_case, case):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    wire.files.ensure_folder(folder)
    args = ("folder", "release", str(folder), "--json", "--actor", "codeteam-land")
    outcome = case["outcome"]
    answer = {"verb": "folder", "ok": outcome != "refused", "outcome": outcome,
              "files": ["a/file"], **case["extra"]}
    answers[args] = (3 if outcome == "refused" else 0, json.dumps(answer))
    if outcome == "refused":
        with pytest.raises(JjError) as caught:
            wire(run).release_folder(folder)
        assert caught.value.answer == {"verb": "folder", "ok": False, "outcome": "refused", "files": ["a/file"]}
    else:
        assert wire(run).release_folder(folder) == case["expected"]
    assert calls == [([wire.binary, "folder", "release", str(folder), "--json", "--actor", "codeteam-land"], folder)]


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
def test_widen_for_run(wire, ccwuji_case, monkeypatch, outcome, sparse, after, expected):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    wire.files.ensure_folder(folder)
    waits = wire.waits
    if outcome in ("large", "refuse-second", "empty", "wait-default-batched", "wait-false-batched"):
        paths = [] if outcome == "empty" else [f"p/{i:04d}-" + "é" * 30 for i in range(3000)]
        batches = []
        answer = {"verb": "folder", "ok": False, "outcome": "refused", "lines": ["widen blocked"]}
        listings = iter(("a\n", after))

        def run_batched(argv, **kwargs):
            if argv[0] == GIT:
                if argv[1:] == ["config", "--get", "core.sparseCheckout"]:
                    return SimpleNamespace(returncode=0, stdout="true\n", stderr="")
                return SimpleNamespace(returncode=0, stdout=next(listings), stderr="")
            assert argv[:4] == [wire.binary, "folder", "widen", str(folder)]
            assert argv[-3:] == ["--json", "--actor", "codeteam-land"]
            batches.append(argv[4:-3])
            refused = outcome == "refuse-second" and len(batches) == 2
            return SimpleNamespace(returncode=1 if refused else 0, stderr="", stdout=json.dumps(
                answer if refused else {"verb": "folder", "ok": True, "outcome": "widened"}))

        failure = None
        try:
            result = wire(run_batched).widen_for_run(folder, paths,
                                         **({"wait": False} if outcome == "wait-false-batched" else {}))
        except JjError as caught:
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
        with pytest.raises(JjError) as caught:
            wire(run_with_sparse).widen_for_run(folder, ("b", "c"), wait=False)
        assert caught.value.answer == answer
        assert calls == [git_config, listing, ([wire.binary, *args], folder)]
        assert waits == [False]
    else:
        assert wire(run_with_sparse).widen_for_run(folder, ("b", "c")) == expected
        assert calls == [git_config, *([listing] if sparse else []), ([wire.binary, *args], folder),
                         git_config, *([listing] if sparse else [])]
        if outcome == "wait-default":
            assert waits == [True]


@pytest.mark.parametrize("outcome", ["narrowed", "already-narrowed",
                                    pytest.param("wait-default", id="wait_contract_default"),
                                    pytest.param("wait-busy", id="wait_contract_busy")])
def test_narrow_folder(wire, ccwuji_case, monkeypatch, outcome):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    wire.files.ensure_folder(folder)
    waits = wire.waits
    args = ("folder", "narrow", str(folder), "--json", "--actor", "codeteam-land")
    answer = ({"verb": "folder", "ok": False, "outcome": "busy",
               "lines": ["the lock /tmp/wuji/folders.lock is held by pid 1; nothing ran"]}
              if outcome == "wait-busy" else
              {"verb": "folder", "ok": True, "outcome": outcome, "paths": ["a"]})
    answers[args] = (4 if outcome == "wait-busy" else 0, json.dumps(answer))
    if outcome == "wait-busy":
        with pytest.raises(JjError) as caught:
            wire(run).narrow_folder(folder, wait=False)
        assert caught.value.answer == answer
        assert waits == [False]
    else:
        assert wire(run).narrow_folder(folder) == ("a",)
        if outcome == "wait-default":
            assert waits == [True]
    assert calls == [([wire.binary, "folder", "narrow", str(folder), "--json", "--actor", "codeteam-land"], folder)]


@pytest.mark.parametrize("scenario,message", [("fixed", None), ("fixed", "review fix"), ("refused", None),
                                               pytest.param("paused", None, id="paused-receipts")])
def test_fold_fix(wire, ccwuji_case, monkeypatch, scenario, message):
    repo, calls, answers, run = ccwuji_case
    args = (("squash", "a", "--fix", "r1", "--message=review fix", "--json", "--actor", "codeteam-land")
            if message else ("squash", "a", "--fix", "r1", "--json", "--actor", "codeteam-land"))
    if scenario == "paused":
        folder = repo / "paused-zone"
        wire.files.ensure_folder(folder)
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
        wire.checkout = show
        count = 0
        def sequenced(argv, **kwargs):
            nonlocal count
            if argv[1:] == ["resolve", "--json", "--actor", "codeteam-land"]:
                count += 1
                if count == 1:
                    answers[tuple(argv[1:])] = (1, json.dumps({"verb": "resolve", "ok": False,
                        "outcome": "files-written", "files": [".jin/state"]}))
                else:
                    assert wire.files.read_bytes(folder / ".jin/state") == b"origin state\n"
                    answers[tuple(argv[1:])] = (0, json.dumps({"verb": "resolve", "ok": True, "outcome": "moved"}))
                    answers[args] = (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                        "change_id": "change", "commit": "commit", "zone_move": {"from": "old", "to": "new"}}))
            return run(argv, **kwargs)
        result = failure = None
        try:
            result = wire(sequenced).fold_fix(repo, "zone/a", "r1", lock=lambda _: contextlib.nullcontext())
        except JjError as caught:
            failure = caught
        assert failure is None, str(failure)
        assert result == (Squash("change", "commit", False), {"from": "old", "to": "new"})
        assert shows == [["git", "-C", str(repo), "show", "origin-oid:.jin/state"]]
        assert calls == [([wire.binary, *args], repo), ([wire.binary, "status", "--json"], folder),
                         *[([wire.binary, "resolve", "--json", "--actor", "codeteam-land"], folder)] * 2,
                         ([wire.binary, *args], repo)]
        assert wire.files.read_text(repo / ".git/codeteam-squash-zone%2Fa") == "change\n"
        assert wire.files.read_text(repo / ".git/codeteam-commit-zone%2Fa") == "change commit\n"
        return
    answer = {"verb": "squash", "ok": scenario == "fixed", "outcome": "squashed" if scenario == "fixed" else "refused",
              "change_id": "change", "commit": "commit", "zone_move": {"from": "old", "to": "new"}}
    answers[args] = (0 if scenario == "fixed" else 3, json.dumps(answer))
    lock = lambda _: contextlib.nullcontext()
    if scenario == "refused":
        with pytest.raises(JjError) as caught:
            wire(run).fold_fix(repo, "zone/a", "r1", message=message, lock=lock)
        assert caught.value.answer == answer
        assert not wire.files.exists(repo / ".git/codeteam-squash-zone%2Fa")
        assert not wire.files.exists(repo / ".git/codeteam-commit-zone%2Fa")
    else:
        assert wire(run).fold_fix(repo, "zone/a", "r1", message=message, lock=lock) == (
            Squash("change", "commit", False), {"from": "old", "to": "new"})
        assert wire.files.read_text(repo / ".git/codeteam-squash-zone%2Fa") == "change\n"
        assert wire.files.read_text(repo / ".git/codeteam-commit-zone%2Fa") == "change commit\n"
    assert calls == [([wire.binary, *args], repo)]


@pytest.mark.parametrize("scenario,expected", [
    ("saved", (("validation/jin", "modified"),)), ("unchanged", ()), ("refused", None),
])
def test_save_paths(wire, ccwuji_case, scenario, expected):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    wire.files.ensure_folder(folder)
    args = ("save", "save validation", "--path", "validation/jin", "--json")
    answer = {"verb": "save", "ok": scenario != "refused", "outcome": scenario,
              "saved": [{"path": "validation/jin", "change": "modified"}] if scenario == "saved" else [],
              "refused_paths": [{"path": "validation/jin", "why": "refused"}] if scenario == "refused" else []}
    answers[args] = (3 if scenario == "refused" else 0, json.dumps(answer))
    if scenario == "refused":
        with pytest.raises(JjError) as caught:
            wire(run).save_paths(folder, ("validation/jin",), "save validation")
        assert caught.value.answer["refused_paths"] == [{"path": "validation/jin", "why": "refused"}]
    else:
        assert wire(run).save_paths(folder, ("validation/jin",), "save validation") == expected
    assert calls == [([wire.binary, "save", "save validation", "--path", "validation/jin", "--json"], folder)]

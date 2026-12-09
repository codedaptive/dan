"""Contract examples for the ccwuji seams on the history facade."""
import contextlib
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("call,argv", [
    pytest.param(lambda p, r: layer.file_list(p, "HEAD", run=r),
                 lambda p: [layer.GIT, "ls-tree", "-r", "--name-only", "-z", "HEAD"], id="file_list"),
    pytest.param(lambda p, r: layer.codeteam_ccwuji(["status"], p, run=r),
                 lambda p: [layer.CCWUJI, "status", "--json", "--actor", "codeteam-land"], id="ccwuji"),
    pytest.param(lambda p, r: layer.narrow_folder(p, run=r),
                 lambda p: [layer.CCWUJI, "folder", "narrow", str(p), "--json", "--actor", "codeteam-land"],
                 id="narrow_folder"),
    pytest.param(lambda p, r: layer.join(p, p, "r1", "zone/a", run=r, lock=lambda _: contextlib.nullcontext()),
                 lambda p: [layer.CCWUJI, "join", "--json"], id="join"),
    pytest.param(lambda p, r: layer.squash(p, p, "main", "zone/a", "message", run=r,
                                           lock=lambda _: contextlib.nullcontext()),
                 lambda p: [layer.CCWUJI, "squash", "a", "--message=message", "--json", "--actor", "codeteam-land"],
                 id="squash"),
    pytest.param(lambda p, r: layer._git(["status"], p, run=r),
                 lambda p: [layer.GIT, "status"], id="git"),
])
def test_config_optional(ccwuji_case, call, argv):
    repo, _, calls, answers, run = ccwuji_case
    answers.update({
        ("ls-tree", "-r", "--name-only", "-z", "HEAD"): (0, "a/file\0"),
        ("status", "--json", "--actor", "codeteam-land"): (0, json.dumps({"verb": "status", "ok": True})),
        ("folder", "narrow", str(repo), "--json", "--actor", "codeteam-land"):
            (0, json.dumps({"verb": "folder", "ok": True, "paths": ["a"]})),
        ("join", "--json"): (1, json.dumps({"verb": "join", "ok": False, "outcome": "conflicted",
                                            "commit": "commit", "files": ["a/file"]})),
        ("squash", "a", "--message=message", "--json", "--actor", "codeteam-land"):
            (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                            "change_id": "change", "commit": "commit"})),
        ("status",): (0, "clean\n"),
    })
    call(repo, run)
    assert calls == [(argv(repo), repo)]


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
    repo, config, calls, answers, run = ccwuji_case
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
    assert layer.join(repo, folder, "r1", "zone/a", config=config, run=run,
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
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "zone"
    folder.mkdir()
    args = (("folder", "refresh", str(folder), "--with", "b", "--with", "c", "--json", "--actor", "codeteam-land")
            if partners else ("folder", "refresh", str(folder), "--json", "--actor", "codeteam-land"))
    answers[args] = (0, json.dumps({"verb": "folder", "ok": True, **answer}))
    assert layer.refresh_with(folder, partners, config=config, run=run) == expected
    assert calls == [([layer.CCWUJI, *args], folder)]


@pytest.mark.parametrize("outcome", ["released", "not-on-partners", "refused"])
def test_release_folder(ccwuji_case, outcome):
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("folder", "release", str(folder), "--json", "--actor", "codeteam-land")
    answer = {"verb": "folder", "ok": outcome != "refused", "outcome": outcome, "files": ["a/file"]}
    answers[args] = (3 if outcome == "refused" else 0, json.dumps(answer))
    if outcome == "refused":
        with pytest.raises(layer.JjError) as caught:
            layer.release_folder(folder, config=config, run=run)
        assert caught.value.answer == answer
    else:
        assert layer.release_folder(folder, config=config, run=run) == outcome
    assert calls == [([layer.CCWUJI, "folder", "release", str(folder), "--json", "--actor", "codeteam-land"], folder)]


@pytest.mark.parametrize("outcome,sparse,after,expected", [
    pytest.param("widened", True, "a\nb\n", ("b",), id="widened"),
    pytest.param("already-widened", True, "a\n", (), id="already-widened"),
    pytest.param("already-widened", False, "a\n", (), id="whole-tree"),
    pytest.param("large", True, "a\nb\nc\n", ("b", "c"), id="large-batched"),
    pytest.param("refuse-second", True, "a\n", (), id="batch-refusal"),
    pytest.param("empty", True, "a\n", (), id="empty"),
])
def test_widen_for_run(ccwuji_case, outcome, sparse, after, expected):
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    if outcome in ("large", "refuse-second", "empty"):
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
            result = layer.widen_for_run(folder, paths, config=config, run=run_batched)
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
        return
    args = ("folder", "widen", str(folder), "b", "c", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "folder", "ok": True, "outcome": outcome, "paths": ["a", "b", "c"]}))
    listings = iter(("a\n", after))

    def run_with_sparse(argv, **kwargs):
        if argv[0] == "/opt/homebrew/bin/git":
            calls.append((list(argv), Path(kwargs["cwd"])))
            if argv[1:] == ["config", "--get", "core.sparseCheckout"]:
                return SimpleNamespace(returncode=0 if sparse else 1, stdout="true\n" if sparse else "", stderr="")
            return SimpleNamespace(returncode=0, stdout=next(listings), stderr="")
        return run(argv, **kwargs)

    assert layer.widen_for_run(folder, ("b", "c"), config=config, run=run_with_sparse) == expected
    git_config = (["/opt/homebrew/bin/git", "config", "--get", "core.sparseCheckout"], folder)
    listing = (["/opt/homebrew/bin/git", "sparse-checkout", "list"], folder)
    assert calls == [git_config, *([listing] if sparse else []), ([layer.CCWUJI, *args], folder),
                     git_config, *([listing] if sparse else [])]


@pytest.mark.parametrize("outcome", ["narrowed", "already-narrowed"])
def test_narrow_folder(ccwuji_case, outcome):
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("folder", "narrow", str(folder), "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "folder", "ok": True, "outcome": outcome, "paths": ["a"]}))
    assert layer.narrow_folder(folder, config=config, run=run) == ("a",)
    assert calls == [([layer.CCWUJI, "folder", "narrow", str(folder), "--json", "--actor", "codeteam-land"], folder)]


@pytest.mark.parametrize("scenario,message", [("fixed", None), ("fixed", "review fix"), ("refused", None)])
def test_fold_fix(ccwuji_case, scenario, message):
    repo, config, calls, answers, run = ccwuji_case
    args = (("squash", "a", "--fix", "r1", "--message=review fix", "--json", "--actor", "codeteam-land")
            if message else ("squash", "a", "--fix", "r1", "--json", "--actor", "codeteam-land"))
    answer = {"verb": "squash", "ok": scenario == "fixed", "outcome": "squashed" if scenario == "fixed" else "refused",
              "change_id": "change", "commit": "commit", "zone_move": {"from": "old", "to": "new"}}
    answers[args] = (0 if scenario == "fixed" else 3, json.dumps(answer))
    lock = lambda _: contextlib.nullcontext()
    if scenario == "refused":
        with pytest.raises(layer.JjError) as caught:
            layer.fold_fix(repo, "zone/a", "r1", message=message, config=config, run=run, lock=lock)
        assert caught.value.answer == answer
        assert not (repo / ".git/codeteam-squash-zone%2Fa").exists()
        assert not (repo / ".git/codeteam-commit-zone%2Fa").exists()
    else:
        assert layer.fold_fix(repo, "zone/a", "r1", message=message, config=config, run=run, lock=lock) == (
            layer.Squash("change", "commit", False), {"from": "old", "to": "new"})
        assert (repo / ".git/codeteam-squash-zone%2Fa").read_text() == "change\n"
        assert (repo / ".git/codeteam-commit-zone%2Fa").read_text() == "change commit\n"
    assert calls == [([layer.CCWUJI, *args], repo)]


@pytest.mark.parametrize("scenario,expected", [
    ("saved", (("validation/jin", "modified"),)), ("unchanged", ()), ("refused", None),
])
def test_save_paths(ccwuji_case, scenario, expected):
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("save", "save validation", "--path", "validation/jin", "--json")
    answer = {"verb": "save", "ok": scenario != "refused", "outcome": scenario,
              "saved": [{"path": "validation/jin", "change": "modified"}] if scenario == "saved" else [],
              "refused_paths": [{"path": "validation/jin", "why": "refused"}] if scenario == "refused" else []}
    answers[args] = (3 if scenario == "refused" else 0, json.dumps(answer))
    if scenario == "refused":
        with pytest.raises(layer.JjError) as caught:
            layer.save_paths(folder, ("validation/jin",), "save validation", config=config, run=run)
        assert caught.value.answer["refused_paths"] == [{"path": "validation/jin", "why": "refused"}]
    else:
        assert layer.save_paths(folder, ("validation/jin",), "save validation", config=config, run=run) == expected
    assert calls == [([layer.CCWUJI, "save", "save validation", "--path", "validation/jin", "--json"], folder)]


@pytest.mark.parametrize("dirty", [True, False], ids=["dirty", "clean"])
def test_drop_jj_folder(ccwuji_case, dirty):
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "workspace"
    (folder / ".jj").mkdir(parents=True)
    answers[(*layer.NO_EDITOR, "diff", "-r", "@", "--name-only")] = (0, "a/file\n" if dirty else "")
    answers[(*layer.NO_EDITOR, "workspace", "forget")] = (0, "")
    if dirty:
        with pytest.raises(layer.JjError) as caught:
            layer.drop_jj_folder(repo, folder, config=config, run=run)
        assert str(folder) in str(caught.value)
        assert folder.exists()
        assert calls == [([layer.JJ, *layer.NO_EDITOR, "diff", "-r", "@", "--name-only"], folder)]
    else:
        assert layer.drop_jj_folder(repo, folder, config=config, run=run) is None
        assert calls == [([layer.JJ, *layer.NO_EDITOR, "diff", "-r", "@", "--name-only"], folder),
                         ([layer.JJ, *layer.NO_EDITOR, "workspace", "forget"], folder)]
        assert not folder.exists()

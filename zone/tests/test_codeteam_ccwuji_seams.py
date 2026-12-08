"""Contract examples for the ccwuji seams on the history facade."""
import contextlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("outcome,expected", [
    ("joined", layer.JoinResult("joined", {})),
    ("rebased", layer.JoinResult("moved", {})),
    ("conflicted", layer.JoinResult("conflicted", {"commit": ("a/file",)})),
])
def test_join(ccwuji_case, outcome, expected):
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("join", "--with", "b", "--with", "c/r2", "--json")
    answers[args] = (1 if outcome == "conflicted" else 0, json.dumps({
        "verb": "join", "ok": outcome != "conflicted", "outcome": outcome,
        "commit": "commit", "files": ["a/file"]}))
    assert layer.join(repo, folder, "r1", "zone/a", config=config, run=run,
                      lock=lambda _: contextlib.nullcontext(), with_=("b", "c/r2")) == expected
    assert calls == [([layer.CCWUJI, "join", "--with", "b", "--with", "c/r2", "--json"], folder)]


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


@pytest.mark.parametrize("outcome,after,expected", [
    pytest.param("widened", "a\nb\n", ("b",), id="widened"),
    pytest.param("already-widened", "a\n", (), id="already-widened"),
])
def test_widen_for_run(ccwuji_case, outcome, after, expected):
    repo, config, calls, answers, run = ccwuji_case
    folder = repo / "request"
    folder.mkdir()
    args = ("folder", "widen", str(folder), "b", "c", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "folder", "ok": True, "outcome": outcome, "paths": ["a", "b", "c"]}))
    listings = iter(("a\n", after))

    def run_with_sparse(argv, **kwargs):
        if argv[0] == "/opt/homebrew/bin/git":
            calls.append((list(argv), Path(kwargs["cwd"])))
            return SimpleNamespace(returncode=0, stdout=next(listings), stderr="")
        return run(argv, **kwargs)

    assert layer.widen_for_run(folder, ("b", "c"), config=config, run=run_with_sparse) == expected
    sparse = (["/opt/homebrew/bin/git", "sparse-checkout", "list"], folder)
    assert calls == [sparse, ([layer.CCWUJI, *args], folder), sparse]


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


@pytest.mark.parametrize("name,args", [
    ("join", ("join",)), ("refresh_with", ("refresh",)), ("release_folder", ("release",)),
    ("widen_for_run", ("widen",)), ("narrow_folder", ("narrow",)),
    ("fold_fix", ("fold",)), ("save_paths", ("save",)),
])
def test_jj_refusals(ccwuji_case, name, args):
    repo, config, calls, _, run = ccwuji_case
    (repo / "team.toml").write_text('[land]\nhistory = "jj"\n')
    folder = repo / "folder"
    folder.mkdir()
    arguments = {"join": (repo, folder, "r", "zone/a"), "refresh_with": (folder, ("b",)),
                 "release_folder": (folder,), "widen_for_run": (folder, ("b",)),
                 "narrow_folder": (folder,), "fold_fix": (repo, "zone/a", "r"),
                 "save_paths": (folder, ("b",), "save")}
    extra = {"with_": ("b",)} if name == "join" else {}
    with pytest.raises(layer.JjError):
        getattr(layer, name)(*arguments[name], config=config, run=run, **extra)
    assert calls == []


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

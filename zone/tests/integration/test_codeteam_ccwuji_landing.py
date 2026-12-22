# codechi:test zit
"""Landing backend calls against a recorded runner (would_merge with partners, join with a source), plus the
read-back refusals after land, publish and back-out, and back-out's origin check."""

import contextlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.model.errors import JjError, PublishRefused
from dan.model.history import (
    JoinResult,
    Landing,
    MergeCheck,
)
from dan.paths.wuji import GIT


@pytest.mark.parametrize("scenario", [
    pytest.param("clean", id="ccwuji-partners-clean"),
    pytest.param("conflict", id="ccwuji-partners-conflict-step-2"),
])
def test_would_merge(wire, ccwuji_case, scenario):
    repo, calls, answers, run = ccwuji_case
    args = ("would-merge", "squash", "--with", "p1", "--with", "p2", "--json", "--actor", "codeteam-land")
    answer = {"verb": "would-merge", "ok": scenario == "clean",
              "outcome": "merges" if scenario == "clean" else "conflict",
              "step": {"number": 2, "commit": "p1"}, "files": ["src/conflict.py"]}
    answers[args] = (0 if scenario == "clean" else 1, json.dumps(answer))
    expected = MergeCheck(scenario == "clean", () if scenario == "clean" else ("src/conflict.py",))
    assert wire(run).would_merge(repo, "integration", "squash", "land",
                             partners=("p1", "p2")) == expected
    assert calls == [([str(Path.home() / ".local/bin/ccwuji"), *args], repo)]


@pytest.mark.parametrize("code,answer,expected,after", [
    pytest.param(0, {"verb": "land", "ok": True, "outcome": "landed",
                     "integration": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                     "settled": [".jin/state.json", "validation/jin/x/r.json"]},
                 (True, "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", (), (),
                  (".jin/state.json", "validation/jin/x/r.json")), None, id="clean-settled"),
    pytest.param(0, {"verb": "land", "ok": True, "outcome": "landed",
                     "integration": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
                 (True, "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", (), (), ()), None, id="clean-no-key"),
    pytest.param(1, {"verb": "land", "ok": False, "outcome": "conflict", "files": ["a.txt"],
                     "settled": ["validation/jin/x/r.json"]},
                 (False, None, ("a.txt",), (), ()), None, id="conflict"),
    pytest.param(3, {"verb": "land", "ok": False, "outcome": "folder-not-moved", "lines": ["y"]},
                 "; integration moved from before to after", (0, "after\n"), id="refusal-moved"),
    pytest.param(3, {"verb": "land", "ok": False, "outcome": "folder-not-moved", "lines": ["y"]},
                 "; integration did not move (still at before)", (0, "before\n"), id="refusal-unmoved"),
    pytest.param(3, {"verb": "land", "ok": False, "outcome": "folder-not-moved", "lines": ["y"]},
                 "; integration's position is unknown (was before): git rev-parse --verify exited 1:",
                 (1, ""), id="refusal-unknown"),
])
def test_land(wire, ccwuji_case, code, answer, expected, after):
    repo, calls, answers, run = ccwuji_case
    commit = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    answers[("rev-parse", "--verify", f"{commit}^{{commit}}")] = (0, commit)
    answers[("log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly,separator=)", commit)] = (0, "")
    answers[("land", commit, "--json", "--actor", "codeteam-land")] = (code, json.dumps(answer))
    reads = []

    def queued_run(argv, **kwargs):
        if argv[0] == GIT and tuple(argv[1:]) == ("rev-parse", "--verify", "refs/heads/integration^{commit}"):
            reads.append(1)
            calls.append((list(argv), Path(kwargs["cwd"])))
            code, output = (0, "before\n") if len(reads) == 1 else after
            return SimpleNamespace(returncode=code, stdout=output, stderr="")
        return run(argv, **kwargs)

    if after is not None:
        with pytest.raises(JjError) as error:
            wire(queued_run).land(repo, repo, "integration", commit, "land")
        assert str(error.value).startswith("ccwuji land folder-not-moved: y")
        assert str(error.value).rstrip().endswith(expected)
    else:
        result = wire(queued_run).land(repo, repo, "integration", commit, "land")
        assert (result.landed, result.position, result.conflicts, result.resolved, getattr(result, "settled", None)) == expected
        assert result == Landing(*expected)


@pytest.mark.parametrize("outcome,expected", [
    pytest.param("joined", JoinResult("joined", {}), id="source-joined"),
    pytest.param("rebased", JoinResult("moved", {}), id="source-moved"),
    pytest.param("conflicted", JoinResult("conflicted", {"commit": ("src/file",)}), id="source-conflicted"),
])
def test_join(wire, ccwuji_case, monkeypatch, outcome, expected):
    repo, calls, answers, run = ccwuji_case
    wire.checkout = lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="", stderr="")
    folder = repo / "request"
    wire.files.ensure_folder(folder)
    args = ("join", "--json")
    answers[args] = (1 if outcome == "conflicted" else 0,
                     json.dumps({"verb": "join", "ok": outcome != "conflicted", "outcome": outcome,
                                 "commit": "commit", "files": ["src/file"]}))
    assert wire(run).join(repo, folder, "request", "zone/a",
                      lock=lambda _: contextlib.nullcontext(), source="source") == expected
    assert calls == [([str(Path.home() / ".local/bin/ccwuji"), *args], folder)]


@pytest.mark.parametrize("scenario", ["base-moved", "base-unmoved-after-publish", "origin-moved", "other-refusal",
                                      "push-false", "push-true", "push-unset"])
def test_publish(wire, ccwuji_case, scenario):
    repo, calls, answers, run = ccwuji_case
    answers[("config", "--get", "codeteam.publishPush")] = {
        "push-false": (0, "false\n"), "push-true": (0, "true\n")}.get(scenario, (1, ""))
    answers[("rev-parse", "main")] = (0, "other\n" if scenario == "base-moved" else "old\n")
    answers[("rev-parse", "integration")] = (0, "new\n")
    plain = ("publish", "--json", "--actor", "codeteam-land")
    no_push = ("publish", "--no-push", "--json", "--actor", "codeteam-land")
    for args in (plain, no_push):
        answers[args] = (0, json.dumps({"verb": "publish", "ok": True, "outcome": "published", "lines": []}))
    refusal = {"verb": "publish", "ok": False, "outcome": scenario, "lines": ["nothing was published"],
               "found": "remote-tip"}
    if scenario in ("origin-moved", "other-refusal"):
        answers[plain] = (3, json.dumps(refusal))
    main_reads = []

    def queued_run(argv, **kwargs):
        if (scenario == "origin-moved" or scenario.startswith("push-")) and argv[0] == GIT \
                and tuple(argv[1:]) == ("rev-parse", "main"):
            main_reads.append(1)
            calls.append((list(argv), Path(kwargs["cwd"])))
            output = "old\n" if len(main_reads) == 1 else ("moved\n" if scenario == "origin-moved" else "new\n")
            return SimpleNamespace(returncode=0, stdout=output, stderr="")
        return run(argv, **kwargs)

    if scenario == "origin-moved":
        with pytest.raises(JjError) as error:
            wire(queued_run).publish(repo, "main", "integration", "old")
        assert isinstance(error.value, PublishRefused)
        assert error.value.position == "remote-tip"
        assert "remote-tip" in str(error.value)
        assert error.value.expected == "old"
        assert "origin-moved" in str(error.value)
    elif scenario == "other-refusal":
        with pytest.raises(JjError) as error:
            wire(queued_run).publish(repo, "main", "integration", "old")
        assert type(error.value) is JjError
        assert error.value.answer == refusal
    elif scenario.startswith("push-"):
        assert wire(queued_run).publish(repo, "main", "integration", "old") == "new"
        expected = no_push if scenario == "push-false" else plain
        assert [(argv, cwd) for argv, cwd in calls if argv[0] == wire.binary] == [([wire.binary, *expected], repo)]
    else:
        with pytest.raises(PublishRefused) as error:
            wire(queued_run).publish(repo, "main", "integration", "old")
        if scenario == "base-moved":
            assert str(error.value) == "base main is at other, not old; nothing was published"
            assert all(argv[0] != wire.binary for argv, _ in calls)
        else:
            assert ([wire.binary, *plain], repo) in calls
            assert "old" in str(error.value)
            assert "new" in str(error.value)


@pytest.mark.parametrize("scenario", ["origin-unresolved", "back-out-refused", "mismatch"])
def test_reset_integration(wire, ccwuji_case, scenario):
    repo, calls, answers, run = ccwuji_case
    args = ("back-out", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "back-out", "ok": True, "outcome": "backed-out",
                                    "lines": [], "integration": "base"}))
    answers[("rev-parse", "main")] = (1, "") if scenario == "origin-unresolved" else (0, "other\n")
    answers[("rev-parse", "--verify", "refs/heads/integration")] = (0, "position\n")
    if scenario == "back-out-refused":
        answers[args] = (3, json.dumps({"verb": "back-out", "ok": False,
                                        "outcome": "folder-not-moved", "lines": ["x"]}))
    with pytest.raises(JjError) as error:
        wire(run).reset_integration(repo, "integration", "main")
    if scenario == "origin-unresolved":
        assert all(argv[0] != wire.binary for argv, _ in calls)
        assert calls[0] == ([GIT, "rev-parse", "main"], repo)
        assert "origin main does not resolve, so nothing was backed out" in str(error.value)
    elif scenario == "back-out-refused":
        assert str(error.value) == "ccwuji back-out folder-not-moved: x; integration is at position"
    else:
        assert str(error.value) == "ccwuji back-out left integration at base, not at main (other)"
        assert ([str(Path.home() / ".local/bin/ccwuji"), *args], repo) in calls
        assert all("jj" not in Path(argv[0]).name for argv, _ in calls)

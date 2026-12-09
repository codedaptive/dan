"""Landing backend calls against a recorded runner (would_merge with partners, join with a source), plus the
read-back refusals after publish and back-out (zone/tests/integration/test_codeteam_ccwuji_landing_real.py proves join, land, publish and reset_integration on real Wuji)."""

import contextlib
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("scenario", [
    pytest.param("clean", id="ccwuji-partners-clean"),
    pytest.param("conflict", id="ccwuji-partners-conflict-step-2"),
])
def test_would_merge(ccwuji_case, scenario):
    repo, config, calls, answers, run = ccwuji_case
    args = ("would-merge", "squash", "--with", "p1", "--with", "p2", "--json", "--actor", "codeteam-land")
    answer = {"verb": "would-merge", "ok": scenario == "clean",
              "outcome": "merges" if scenario == "clean" else "conflict",
              "step": {"number": 2, "commit": "p1"}, "files": ["src/conflict.py"]}
    answers[args] = (0 if scenario == "clean" else 1, json.dumps(answer))
    expected = layer.MergeCheck(scenario == "clean", () if scenario == "clean" else ("src/conflict.py",))
    assert layer.would_merge(repo, "integration", "squash", "land", config=config, run=run,
                             partners=("p1", "p2")) == expected
    assert calls == [([str(Path.home() / ".local/bin/ccwuji"), *args], repo)]


@pytest.mark.parametrize("outcome,expected", [
    pytest.param("joined", layer.JoinResult("joined", {}), id="source-joined"),
    pytest.param("rebased", layer.JoinResult("moved", {}), id="source-moved"),
    pytest.param("conflicted", layer.JoinResult("conflicted", {"commit": ("src/file",)}), id="source-conflicted"),
])
def test_join(ccwuji_case, monkeypatch, outcome, expected):
    repo, config, calls, answers, run = ccwuji_case
    monkeypatch.setattr(layer, "subprocess", SimpleNamespace(
        run=lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="", stderr=""),
        DEVNULL=subprocess.DEVNULL))
    folder = repo / "request"
    folder.mkdir()
    args = ("join", "--json")
    answers[args] = (1 if outcome == "conflicted" else 0,
                     json.dumps({"verb": "join", "ok": outcome != "conflicted", "outcome": outcome,
                                 "commit": "commit", "files": ["src/file"]}))
    assert layer.join(repo, folder, "request", "zone/a", config=config, run=run,
                      lock=lambda _: contextlib.nullcontext(), source="source") == expected
    assert calls == [([str(Path.home() / ".local/bin/ccwuji"), *args], folder)]


@pytest.mark.parametrize("moved", [True, False], ids=["base-moved", "base-unmoved-after-publish"])
def test_publish(ccwuji_case, moved):
    repo, config, calls, answers, run = ccwuji_case
    answers[("rev-parse", "main")] = (0, "other\n" if moved else "old\n")
    answers[("rev-parse", "integration")] = (0, "new\n")
    args = ("publish", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "publish", "ok": True, "outcome": "published", "lines": []}))
    with pytest.raises(layer.PublishRefused):
        layer.publish(repo, "main", "integration", "old", config=config, run=run)
    if moved:
        assert all(argv[0] != str(Path.home() / ".local/bin/ccwuji") for argv, _ in calls)
    else:
        # ccwuji answers ok, yet the base still reads the old commit afterwards: the read-back refuses.
        assert ([str(Path.home() / ".local/bin/ccwuji"), *args], repo) in calls


def test_reset_integration(ccwuji_case):
    repo, config, calls, answers, run = ccwuji_case
    args = ("back-out", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "back-out", "ok": True, "outcome": "backed-out",
                                    "lines": [], "integration": "base"}))
    answers[("rev-parse", "main")] = (0, "other\n")
    with pytest.raises(layer.JjError):
        layer.reset_integration(repo, "integration", "main", config=config, run=run)
    assert ([str(Path.home() / ".local/bin/ccwuji"), *args], repo) in calls
    assert all("jj" not in Path(argv[0]).name for argv, _ in calls)

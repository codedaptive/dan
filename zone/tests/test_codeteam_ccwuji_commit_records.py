"""Commit-record outcomes of squash, rework and withdraw under history "ccwuji" and jj, with every command faked."""

import json
import os
from pathlib import Path

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("code,answer,error,message", [
    pytest.param(0, {"verb": "squash", "ok": True, "outcome": "squashed", "lines": [], "change_id": "change",
                     "commit": "commit"}, None, "review a", id="squashed"),
    pytest.param(3, {"verb": "squash", "ok": False, "outcome": "refused", "lines": [], "change_id": "change",
                     "commit": "commit"}, "squash refused", "review a", id="refused"),
    pytest.param(0, {"verb": "squash", "ok": True, "outcome": "nothing-to-squash", "zone": "a", "source": "zone/a"},
                 "zone zone/a has nothing to squash", "review a", id="nothing-to-squash"),
])
def test_squash(ccwuji_case, code, answer, error, message):
    repo, config, calls, answers, run = ccwuji_case
    args = ("squash", "a", f"--message={message}", "--json", "--actor", "codeteam-land")
    answers[args] = (code, json.dumps(answer))
    if error is None:
        assert layer.squash(repo, repo / "zone", "main", "zone/a", message, config=config, run=run) == \
            layer.Squash("change", "commit", False)
    else:
        with pytest.raises(layer.JjError, match=error):
            layer.squash(repo, repo / "zone", "main", "zone/a", message, config=config, run=run)
    assert calls == [([str(Path.home() / ".local/bin/ccwuji"), *args], repo)]
    record = repo / ".git" / "codeteam-squash-zone%2Fa"
    commit_record = repo / ".git" / "codeteam-commit-zone%2Fa"
    if error is None:
        assert record.exists() and record.read_text() == "change\n"
        assert commit_record.exists() and commit_record.read_text() == "change commit\n"
    else:
        assert not record.exists()
        assert not commit_record.exists()


def test_rework(ccwuji_case):
    repo, config, _, answers, run = ccwuji_case
    record = repo / ".git" / "codeteam-squash-zone%2Fa"
    record.write_text("change\n")
    os.utime(record, ns=(1_000_000_000, 1_000_000_000))
    commit_record = repo / ".git" / "codeteam-commit-zone%2Fa"
    commit_record.write_text("change oldcommit\n")
    answers[("for-each-ref", "--format=%(contents)", "refs/wuji/squash/a")] = (0, "review a\n\nWuji-Change-Id: change\n")
    answers[("squash", "a", "--message=review a", "--json", "--actor", "codeteam-land")] = (
        0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed", "lines": [],
                       "change_id": "change", "commit": "newcommit"}))
    assert layer.rework(repo, repo / "zone", "main", "zone/a", config=config, run=run) == \
        layer.Squash("change", "newcommit", False)
    assert record.read_text() == "change\n"
    assert record.stat().st_mtime_ns == 1_000_000_000
    assert commit_record.read_text() == "change newcommit\n"


@pytest.mark.parametrize("exists", [True, False], ids=["withdrawn", "missing-squash"])
def test_withdraw(ccwuji_case, exists):
    repo, config, calls, answers, run = ccwuji_case
    record = repo / ".git" / "codeteam-squash-zone%2Fa"
    commit_record = repo / ".git" / "codeteam-commit-zone%2Fa"
    if exists:
        record.write_text("change\n")
        commit_record.write_text("change commit\n")
    answers[("rev-parse", "refs/wuji/squash/a")] = (0, "commit\n") if exists else (1, "")
    args = ("withdraw", "a", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "withdraw", "ok": True, "outcome": "withdrawn",
                                    "lines": [], "change_id": "change", "withdrawn": "commit"}))
    kept = []
    def keep(commit):
        kept.append((commit, list(calls)))
    if exists:
        assert layer.withdraw(repo, repo / "zone", "main", "zone/a", config=config, run=run, keep=keep) == \
            layer.Squash("change", "commit", False)
        assert kept and kept[0][0] == "commit"
        assert all("withdraw" not in argv for argv, _ in kept[0][1])
        assert ([str(Path.home() / ".local/bin/ccwuji"), *args], repo) in calls
        assert not record.exists() and not commit_record.exists()
    else:
        with pytest.raises(layer.JjError, match="zone zone/a has no squash to withdraw"):
            layer.withdraw(repo, repo / "zone", "main", "zone/a", config=config, run=run, keep=keep)
        assert not kept
        assert all("withdraw" not in argv for argv, _ in calls)


@pytest.mark.parametrize("history", ["jj"])
def test_withdraw_jj(jj_case):
    repo, config, calls, answers, run = jj_case
    folder = repo / "zone"
    record = repo / ".jj" / "codeteam-squash-zone%2Fa"
    record.write_text("nxrrlxty\n")
    commit_record = repo / ".jj" / "codeteam-commit-zone%2Fa"
    commit_record.write_text("nxrrlxty c0ffee\n")
    place = ("log", "--no-graph", "-r", "change_id(nxrrlxty)", "-T", 'commit_id ++ " " ++ if(self.contained_in("::main"), "published", if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')
    answers[place] = ("c0ffee current\n", "")
    kept = []
    assert layer.withdraw(repo, folder, "main", "zone/a", config=config, run=run,
                          keep=lambda commit: kept.append((commit, list(calls)))) == layer.Squash("nxrrlxty", "c0ffee", False)
    assert kept[0][0] == "c0ffee"
    assert kept[0][1] == calls[:3]
    assert calls == [(command, folder) for command in [("--version",), place,
        ("log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        ("metaedit", "--update-change-id", "nxrrlxty"),
        ("new", "zone/a"), ("log", "--no-graph", "-r", "main..zone/a", "-T", 'if(conflict, commit_id ++ "\\n")')]]
    assert not record.exists()
    assert not commit_record.exists()

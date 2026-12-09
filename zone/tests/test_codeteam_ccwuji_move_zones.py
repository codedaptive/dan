"""move_zones: the ZIT locks, the one ccwuji after-publish, and the re-squash of a stale squash out."""

import contextlib
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


# The current-stale and current-at-origin re-squashes are proven on real Wuji in
# zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_move_zones.
@pytest.mark.parametrize("scenario", ["missing-published", "published-locked", "other-locked", "folder-refused", "argv",
                                      "nothing-to-squash"])
def test_move_zones(ccwuji_case, scenario):
    repo, config, calls, answers, run = ccwuji_case
    folders = {"zone/a": repo / "a", "zone/b": repo / "b"}
    locked = {"published-locked": "zone%2Fa", "other-locked": "zone%2Fb"}.get(scenario)
    def try_lock(path):
        return contextlib.nullcontext(locked is None or locked not in str(path))

    if scenario == "missing-published":
        with pytest.raises(ValueError):
            layer.move_zones(repo, "main", folders, config=config, run=run, try_lock=try_lock)
        assert calls == []
        return

    moves = [] if scenario == "other-locked" else ["--move", "b"]
    args = ("after-publish", "a", *moves, "--json", "--actor", "codeteam-land")
    refused = scenario == "folder-refused"
    resquashed = scenario == "nothing-to-squash"
    answers[args] = (3 if refused else 0, json.dumps({
        "verb": "after-publish", "ok": not refused, "outcome": "refused" if refused else "moved",
        "lines": [], "moved": ["a"] if refused or not moves else ["a", "b"],
        "current": [], "conflicted": [], "rebase": [], "folders_moved": [],
        "folders_refused": [str(folders["zone/b"])] if refused else [], "folders_failed": [],
    }))
    squash = ("squash", "b", "--message=review b", "--json", "--actor", "codeteam-land")
    if resquashed:
        # b has a squash out: its ref's commit is not in main.
        answers[("rev-parse", "--verify", "--quiet", "refs/wuji/squash/b^{commit}")] = (0, "c0ffee\n")
        answers[("rev-list", "-n", "1", "main..c0ffee")] = (0, "c0ffee\n")
        answers[("rev-parse", "c0ffee^", "main^{commit}")] = (0, "oldbase\nnewbase\n")
        answers[("for-each-ref", "--format=%(contents)", "refs/wuji/squash/b")] = (
            0, "review b\n\n- r2: b work\n\nWuji-Change-Id: kchange\n")
        answers[squash] = (0, json.dumps({"verb": "squash", "ok": True,
                                          "outcome": "nothing-to-squash",
                                          "zone": "b", "source": "zone/b", "commit": "newc0ffee",
                                          "change_id": "kchange"}))
    def run_with_absent_refs(argv, **kwargs):
        if argv[0] == layer.GIT and tuple(argv[1:]) not in answers:
            calls.append((list(argv), Path(kwargs["cwd"])))
            return SimpleNamespace(returncode=1, stdout="", stderr="")
        return run(argv, **kwargs)

    result = layer.move_zones(repo, "main", folders, config=config, run=run_with_absent_refs,
                              try_lock=try_lock, published="zone/a")
    if scenario == "published-locked":
        assert [result[key].status for key in folders] == ["later", "later"]
        assert calls == []
        return
    assert result["zone/a"].status == "moved"
    assert result["zone/b"].status == {"other-locked": "later", "folder-refused": "failed"}.get(scenario, "moved")
    if refused:
        assert "ccwuji after-publish refused" in result["zone/b"].error
    if resquashed:
        assert (result["zone/b"].squash, result["zone/b"].squash_commit) == (None, None)
    ccwuji_calls = [(argv, cwd) for argv, cwd in calls if argv[0] == layer.CCWUJI]
    assert ccwuji_calls == [([layer.CCWUJI, *args], repo),
                        *([([layer.CCWUJI, *squash], repo)] if resquashed else [])]


@pytest.mark.parametrize("scenario,statuses,after_count,squash_count,rereview_count", [
    ("after-busy", ["later", "later"], 1, 0, 0),
    ("after-folders-busy", ["later", "later"], 1, 0, 0),
    ("after-oplog", ["later", "later"], 1, 0, 0),
    ("rereview-oplog", ["moved", "later"], 1, 1, 1),
    ("vanished-once", ["moved", "moved"], 2, 0, 0),
    ("vanished-twice", ["failed", "failed"], 2, 0, 0),
    ("squash-busy", ["moved", "failed"], 1, 1, 0),
    ("squash-oplog", ["moved", "failed"], 1, 1, 0),
    ("rereview-busy", ["moved", "later"], 1, 1, 1),
    ("rereview-next-pass", ["moved", "moved"], 1, 0, 1),
])
def test_move_zones_retry(ccwuji_case, monkeypatch, scenario, statuses, after_count, squash_count, rereview_count):
    repo, config, calls, answers, run = ccwuji_case
    folders = {"zone/a": repo / "a", "zone/b": repo / "b"}
    after = ("after-publish", "a", "--move", "b", "--json", "--actor", "codeteam-land")
    squash = ("squash", "b", "--message=review b", "--json", "--actor", "codeteam-land")
    rereview = ("rereview", "old", "newc0ffee", "--json", "--actor", "codeteam-land")
    moved = (0, json.dumps({"verb": "after-publish", "ok": True, "outcome": "moved", "moved": ["a", "b"]}))
    current = (0, json.dumps({"verb": "after-publish", "ok": True, "outcome": "moved",
                              "moved": ["a"], "current": ["b"]}))
    def busy(verb):
        return (4, json.dumps({"verb": verb, "ok": False, "outcome": "busy", "lines": [
            f"the lock {repo}/.git/wuji/locks/land.lock is held by pid 123 on host for op K since 123 (unix seconds); nothing ran"]}))
    def oplog(verb):
        return (5, json.dumps({"verb": verb, "ok": False, "outcome": "failed", "exit": 5,
            "next": "repeat the same command", "lines": [
                f"the op log's lock: {repo}/.git/wuji/locks/oplog.lock is held by pid 123 on host h for op K since 123 (unix seconds); wait for it to finish"],
            "owner": None}))
    failed = (1, json.dumps({"verb": "after-publish", "ok": False, "outcome": "failed",
                             "lines": [f"git could not find the git dir of {repo / 'gone'}"]}))
    folders_busy = (4, json.dumps({"verb": "after-publish", "ok": False, "outcome": "busy", "exit": 4,
        "next": "repeat the same command later", "lines": [
            f"the lock {repo}/.git/wuji/locks/folders.lock is held by pid 78284 on bob-mbpm for op held-by-test since 1796817662 (unix seconds); nothing ran"],
        "owner": "pid 78284 on bob-mbpm", "holder_pid": 78284, "holder_host": "bob-mbpm",
        "holder_key": "held-by-test", "since": 1796817662}))
    queues = {after: {"after-busy": [busy("after-publish")], "after-folders-busy": [folders_busy],
                      "after-oplog": [oplog("after-publish")],
                      "vanished-once": [failed, moved], "vanished-twice": [failed, failed],
                      "rereview-next-pass": [current]}.get(scenario, [moved])}
    if scenario in ("squash-busy", "squash-oplog", "rereview-busy", "rereview-oplog", "rereview-next-pass"):
        commit = "newc0ffee" if scenario == "rereview-next-pass" else "c0ffee"
        answers.update({("rev-parse", "--verify", "--quiet", "refs/wuji/squash/b^{commit}"): (0, f"{commit}\n"),
                        ("rev-list", "-n", "1", f"main..{commit}"): (0, f"{commit}\n"),
                        ("rev-parse", f"{commit}^", "main^{commit}"):
                            (0, "newbase\nnewbase\n" if scenario == "rereview-next-pass" else "oldbase\nnewbase\n"),
                        ("for-each-ref", "--format=%(contents)", "refs/wuji/squash/b"):
                            (0, "review b\n\n- r2: b work\n\nWuji-Change-Id: kchange\n")})
        queues[squash] = [busy("squash") if scenario == "squash-busy" else
                          oplog("squash") if scenario == "squash-oplog" else
                          (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                                          "change_id": "kchange", "commit": "newc0ffee"}))]
        queues[rereview] = [busy("rereview") if scenario == "rereview-busy" else
                            oplog("rereview") if scenario == "rereview-oplog" else
                            (0, json.dumps({"verb": "rereview", "ok": True, "same_patch": True}))]
    def queued_run(argv, **kwargs):
        key = tuple(argv[1:])
        if argv[0] == layer.CCWUJI and key in queues:
            calls.append((list(argv), Path(kwargs["cwd"])))
            queue = queues[key]
            code, output = queue.pop(0) if len(queue) > 1 else queue[0]
            return SimpleNamespace(returncode=code, stdout=output, stderr="")
        if argv[0] == layer.GIT and key not in answers:
            calls.append((list(argv), Path(kwargs["cwd"])))
            return SimpleNamespace(returncode=1, stdout="", stderr="")
        return run(argv, **kwargs)
    def no_sleep(_seconds):
        raise AssertionError("move_zones must not wait")
    monkeypatch.setattr(time, "sleep", no_sleep)
    result = layer.move_zones(repo, "main", folders, config=config, run=queued_run,
                              try_lock=lambda path: contextlib.nullcontext(True), published="zone/a",
                              approved={"zone/b": "old"})
    count = lambda args: sum(argv[1:] == list(args) for argv, _ in calls if argv[0] == layer.CCWUJI)
    assert [result[key].status for key in folders] == statuses
    assert (count(after), count(squash), count(rereview)) == (after_count, squash_count, rereview_count)
    if scenario == "vanished-twice":
        assert all(f"git could not find the git dir of {repo / 'gone'}" in result[key].error for key in folders)
    if scenario == "squash-busy":
        assert "busy" in result["zone/b"].error
    if scenario == "squash-oplog":
        assert "oplog.lock" in result["zone/b"].error
    if scenario == "rereview-next-pass":
        assert (result["zone/b"].squash, result["zone/b"].squash_commit) == ("unchanged", "newc0ffee")

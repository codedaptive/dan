# codechi:test zit
"""move_zones: the ZIT locks, the one ccwuji after-publish, and the re-squash of a stale squash out."""

import contextlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.model.history import (
    ZoneMove,
)
from dan.paths.wuji import GIT


@pytest.mark.parametrize("scenario", ["no-published", "empty-published", "no-published-none-free", "published-locked", "other-locked", "folder-refused", "argv",
                                      "nothing-to-squash", "squash-of-refused", "zone-held", "folder-failed",
                                      "conflict", "conflict-folder-refused", "conflict-partner-merge", "git-failed",
                                      "conflict-paused", "already-paused"])
def test_move_zones(wire, ccwuji_case, scenario):
    repo, calls, answers, run = ccwuji_case
    folders = {"zone/a": repo / "a", "zone/b": repo / "b"}
    locked = {"published-locked": "zone%2Fa", "other-locked": "zone%2Fb"}.get(scenario)
    lock_paths = []
    def try_lock(path):
        lock_paths.append(path)
        return contextlib.nullcontext(scenario != "no-published-none-free" and (locked is None or locked not in str(path)))

    no_published = scenario in ("no-published", "empty-published", "no-published-none-free")
    moves = (["--move", "a", "--move", "b"] if no_published else
             [] if scenario == "other-locked" else ["--move", "b"])
    args = ("after-publish", *([] if no_published else ["a"]), *moves, "--json", "--actor", "codeteam-land")
    resquashed = scenario == "nothing-to-squash"
    exit_code, outcome = {
        "folder-refused": (3, "folder-not-moved"), "squash-of-refused": (3, "refused"),
        "zone-held": (3, "zone-held"), "folder-failed": (5, "folder-failed"),
        "conflict-folder-refused": (3, "folder-not-moved"), "git-failed": (5, "failed"),
        "conflict": (0, "after-published"), "conflict-partner-merge": (0, "after-published"),
        "conflict-paused": (0, "after-published"), "already-paused": (0, "after-published"),
    }.get(scenario, (0, "moved"))
    answer = {"verb": "after-publish", "ok": exit_code == 0, "outcome": outcome, "exit": exit_code,
              "next": None, "lines": [], "owner": None}
    if scenario == "squash-of-refused":
        answer["lines"] = [
            "zone a's published squash was made from c0ffee, which zone a does not hold, itself or as a recorded replay",
            "any zone named before it was already moved; no zone folder was brought to its tip",
        ]
    elif scenario == "git-failed":
        answer["lines"] = ["git failed while reading or replaying a zone",
                           "any zone named before it was already moved; no zone folder was brought to its tip"]
    else:
        conflict = scenario in ("conflict", "conflict-folder-refused", "conflict-partner-merge", "conflict-paused")
        answer.update({
            "moved": ["a"] if not moves or scenario in ("zone-held", "folder-failed", "already-paused") or conflict else ["a", "b"],
            "current": [], "conflicted": ["b"] if conflict else [], "rebase": [], "folders_moved": [],
            "folders_refused": ([str(folders["zone/b"])] if scenario == "folder-refused" else
                                [str(folders["zone/a"])] if scenario == "conflict-folder-refused" else []),
            "folders_failed": [str(folders["zone/a"])] if scenario == "folder-failed" else [],
            "on_merge": [str(folders["zone/b"])] if scenario == "conflict-partner-merge" else [],
            "held": ["b"] if scenario == "zone-held" else [],
        })
        if scenario == "zone-held":
            answer["owner"] = "the holders of the join locks listed"
            answer["lines"] = ["zone a moved from old to new", "zone a has no zone folder",
                               "zone b not moved: join-b is held by pid 123 on h since 1796817662 (unix seconds)"]
        if conflict:
            answer["lines"] = ["zone a moved from old to new", "zone a has no zone folder",
                               "zone b left in place at tip: replaying c1 onto origin conflicts in:", "file1"]
            if scenario == "conflict-folder-refused":
                answer["owner"] = "the zone folders listed"
                answer["lines"][1:2] = [f"the zone folder {folders['zone/a']} was not brought to new: local changes are in the way at:",
                                         "dirty", "nothing in it changed"]
            if scenario == "conflict-partner-merge":
                answer["lines"].append(f"left {folders['zone/b']}: on a partner merge for a run; ccwuji folder refresh brings it to the tip")
            else:
                answer["lines"].extend(["file2", "zone b has no zone folder"])
        if scenario in ("conflict-paused", "already-paused"):
            answer["paused"] = [{"zone": "b", "folder": str(folders["zone/b"]), "commit": "c1"}]
            answer["owner"] = "the zone's coordinator"
            answer["lines"] = ["zone a moved from old to new", "zone a has no zone folder"]
            if scenario == "conflict-paused":
                answer["lines"].extend([f"zone b left in place: its replay onto origin conflicted at c1; paused in {folders['zone/b']}",
                                        "file1", "file2", f"the zone folder {folders['zone/b']} is already at tip"])
            else:
                answer["lines"].append(f"zone b is paused in {folders['zone/b']}: ccwuji resolve there first")
    answers[args] = (exit_code, json.dumps(answer))
    squash = ("squash", "b", "--message=review b", "--json", "--actor", "codeteam-land")
    if resquashed or scenario in ("conflict-paused", "already-paused"):
        answers[("log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly)", "c0ffee")] = (0, "source\n")
        counts = "--format=%(trailers:key=Wuji-Request,valueonly)%x00"
        answers[("log", counts, "c0ffee^1..source")] = (0, "r2\n\0\n")
        answers[("log", counts, "main..refs/heads/zone/b")] = (0, "r2\n\0\n")
        answers[("for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/squash/b")] = (
            0, "refs/wuji/squash/b c0ffee\n")
        answers[("rev-list", "-n", "1", "main..c0ffee")] = (0, "c0ffee\n")
        answers[("rev-parse", "c0ffee^", "main^{commit}")] = (0, "oldbase\nnewbase\n")
        answers[("for-each-ref", "--format=%(contents)", "refs/wuji/squash/b")] = (
            0, "review b\n\n- r2: b work\n\nWuji-Change-Id: kchange\n")
        answers[squash] = (0, json.dumps({"verb": "squash", "ok": True,
                                          "outcome": "nothing-to-squash",
                                          "zone": "b", "source": "zone/b", "commit": "newc0ffee",
                                          "change_id": "kchange"}))
    def run_with_absent_refs(argv, **kwargs):
        if argv[0] == GIT and tuple(argv[1:]) not in answers:
            calls.append((list(argv), Path(kwargs["cwd"])))
            absent = tuple(argv[1:3]) == ("for-each-ref", "--format=%(refname) %(objectname)")
            return SimpleNamespace(returncode=0 if absent else 1, stdout="", stderr="")
        return run(argv, **kwargs)

    result = wire(run_with_absent_refs).move_zones(repo, "main", folders,
                              try_lock=try_lock, published="" if scenario == "empty-published" else None if no_published else "zone/a",
                              approved={"zone/b": "old"} if scenario in ("conflict-paused", "already-paused") else None)
    if no_published:
        assert lock_paths == [repo / ".git" / "codeteam-zit-zone%2Fa.lock",
                              repo / ".git" / "codeteam-zit-zone%2Fb.lock"]
    if scenario == "no-published-none-free":
        assert [result[key].status for key in folders] == ["later", "later"]
        assert not [argv for argv, _ in calls if argv[0] == wire.binary]
        return
    if scenario in ("conflict-paused", "already-paused"):
        assert result["zone/b"] == {
            "conflict-paused": ZoneMove("conflicted", {"c1": ("file1", "file2")}, None, None, None),
            "already-paused": ZoneMove("conflicted", {}, None, None, None),
        }[scenario]
    if scenario == "published-locked":
        assert [result[key].status for key in folders] == ["later", "later"]
        assert calls == []
        return
    assert [result[key].status for key in folders] == {
        "other-locked": ["moved", "later"], "folder-refused": ["moved", "failed"],
        "squash-of-refused": ["refused", "refused"], "zone-held": ["moved", "later"],
        "folder-failed": ["failed", "failed"], "git-failed": ["failed", "failed"],
        "conflict": ["moved", "conflicted"], "conflict-folder-refused": ["failed", "conflicted"],
        "conflict-partner-merge": ["moved", "conflicted"],
        "conflict-paused": ["moved", "conflicted"], "already-paused": ["moved", "conflicted"],
    }.get(scenario, ["moved", "moved"])
    error_text = {"folder-refused": "folder-not-moved",
                  "squash-of-refused": "zone a's published squash was made from c0ffee"}.get(scenario)
    if error_text:
        assert error_text in result["zone/b"].error
    if scenario == "zone-held":
        assert result["zone/b"].error is None
    if scenario in ("conflict", "conflict-folder-refused", "conflict-partner-merge"):
        assert result["zone/b"].conflicts == {
            "conflict": {"c1": ("file1", "file2")},
            "conflict-folder-refused": {"c1": ("file1", "file2")},
            "conflict-partner-merge": {"c1": ("file1",)},
        }[scenario]
    if resquashed:
        assert (result["zone/b"].squash, result["zone/b"].squash_commit) == (None, None)
    ccwuji_calls = [(argv, cwd) for argv, cwd in calls if argv[0] == wire.binary]
    assert ccwuji_calls == [([wire.binary, *args], repo),
                        *([([wire.binary, *squash], repo)] if resquashed else [])]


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
    ("held-back", ["moved", "moved"], 1, 1, 1),
    ("receipt-carried", ["moved", "moved"], 1, 1, 1),
    ("receipt-after", ["moved", "moved"], 1, 0, 0),
    ("glued-trailers", ["moved", "moved"], 1, 1, 1),
    ("mixed-commit", ["moved", "moved"], 1, 0, 0),
])
def test_move_zones_retry(wire, ccwuji_case, monkeypatch, scenario, statuses, after_count, squash_count, rereview_count):
    repo, calls, answers, run = ccwuji_case
    folders = {"zone/a": repo / "a", "zone/b": repo / "b"}
    after = ("after-publish", "a", "--move", "b", "--json", "--actor", "codeteam-land")
    message = ("review b\n\nFIX-FORWARD: a.py:1 sev 3 (b) test: x" if scenario == "glued-trailers" else "review b")
    squash = ("squash", "b", f"--message={message}", "--json", "--actor", "codeteam-land")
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
    if squash_count or rereview_count or scenario in ("receipt-after", "mixed-commit"):
        counts = "--format=%(trailers:key=Wuji-Request,valueonly)%x00"
        answers[("log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly)", "c0ffee")] = (0, "source\n")
        answers[("log", counts, "c0ffee^1..source")] = (0, "r2\n\0\n")
        answers[("log", counts, "main..refs/heads/zone/b")] = (0, "r2\n\0\n")
        if scenario == "held-back":
            answers[("log", counts, "main..refs/heads/zone/b")] = (0, "r3\n\0\nr2\n\0\n")
            squash = ("squash", "b", "--message=review b", "--without", "r3", "--json", "--actor", "codeteam-land")
        if scenario == "mixed-commit":
            answers[("log", counts, "main..refs/heads/zone/b")] = (0, "r3\nr2\n\0\n")
            squash = ("squash", "b", "--message=review b", "--without", "r3", "--json", "--actor", "codeteam-land")
        if scenario == "receipt-carried":
            answers[("log", counts, "c0ffee^1..source")] = (0, "\n\0\nr2\n\0\n")
            answers[("log", counts, "main..refs/heads/zone/b")] = (0, "\n\0\nr2\n\0\n")
        if scenario == "receipt-after":
            answers[("log", counts, "main..refs/heads/zone/b")] = (0, "r2\n\0\n\n\0\n")
        commit = "newc0ffee" if scenario == "rereview-next-pass" else "c0ffee"
        ref_message = ("review b\n\n- r2: b work\n\nFIX-FORWARD: a.py:1 sev 3 (b) test: x\n"
                       "Wuji-Change-Id: kchange\nWuji-Zone: b\nWuji-Squash-Of: source\n"
                       if scenario == "glued-trailers" else
                       "review b\n\n- r2: b work\n\nWuji-Change-Id: kchange\n")
        answers.update({("for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/squash/b"):
                            (0, f"refs/wuji/squash/b {commit}\n"),
                        ("rev-list", "-n", "1", f"main..{commit}"): (0, f"{commit}\n"),
                        ("rev-parse", f"{commit}^", "main^{commit}"):
                            (0, "newbase\nnewbase\n" if scenario == "rereview-next-pass" else "oldbase\nnewbase\n"),
                        ("for-each-ref", "--format=%(contents)", "refs/wuji/squash/b"): (0, ref_message)})
        queues[squash] = [busy("squash") if scenario == "squash-busy" else
                          oplog("squash") if scenario == "squash-oplog" else
                          (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                                          "change_id": "kchange", "commit": "newc0ffee"}))]
        queues[rereview] = [busy("rereview") if scenario == "rereview-busy" else
                            oplog("rereview") if scenario == "rereview-oplog" else
                            (0, json.dumps({"verb": "rereview", "ok": True, "same_patch": True}))]
    def queued_run(argv, **kwargs):
        key = tuple(argv[1:])
        if argv[0] == wire.binary and key in queues:
            calls.append((list(argv), Path(kwargs["cwd"])))
            queue = queues[key]
            code, output = queue.pop(0) if len(queue) > 1 else queue[0]
            return SimpleNamespace(returncode=code, stdout=output, stderr="")
        if argv[0] == GIT and key not in answers:
            calls.append((list(argv), Path(kwargs["cwd"])))
            absent = key[:2] == ("for-each-ref", "--format=%(refname) %(objectname)")
            return SimpleNamespace(returncode=0 if absent else 1, stdout="", stderr="")
        return run(argv, **kwargs)
    def no_sleep(_seconds):
        raise AssertionError("move_zones must not wait")
    monkeypatch.setattr(wire.clock, "sleep", no_sleep)
    result = wire(queued_run).move_zones(repo, "main", folders,
                              try_lock=lambda path: contextlib.nullcontext(True), published="zone/a",
                              approved={"zone/b": "old"})
    count = lambda args: sum(argv[1:] == list(args) for argv, _ in calls if argv[0] == wire.binary)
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
    if scenario == "receipt-after":
        assert (result["zone/b"].squash, result["zone/b"].squash_commit) == ("pending", "c0ffee")
        assert "no Wuji-Request" in result["zone/b"].error
    if scenario == "mixed-commit":
        assert (result["zone/b"].squash, result["zone/b"].squash_commit) == ("pending", "c0ffee")
        assert "r2, r3" in result["zone/b"].error

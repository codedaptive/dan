"""move_zones under history "mr": the ZIT locks, the one mr after-publish, and the re-squash of a stale squash out."""

import contextlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("scenario", ["missing-published", "published-locked", "other-locked", "folder-refused", "argv",
                                      "current-stale", "current-at-origin", "nothing-to-squash"])
def test_move_zones(mr_case, scenario):
    repo, config, calls, answers, run = mr_case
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
    current = scenario in ("current-stale", "current-at-origin")
    resquashed = scenario == "nothing-to-squash"
    answers[args] = (1 if refused else 0, json.dumps({
        "verb": "after-publish", "ok": not refused, "outcome": "refused" if refused else "moved",
        "lines": [], "moved": ["a"] if refused or current or not moves else ["a", "b"],
        "current": ["b"] if current else [], "conflicted": [], "rebase": [], "folders_moved": [],
        "folders_refused": [str(folders["zone/b"])] if refused else [], "folders_failed": [],
    }))
    squash = ("squash", "b", "--message=review b", "--json", "--actor", "codeteam-land")
    if current or resquashed:
        # b has a squash out: its ref's commit is not in main.
        answers[("rev-parse", "--verify", "--quiet", "refs/mortar/squash/b^{commit}")] = (0, "c0ffee\n")
        answers[("rev-list", "-n", "1", "main..c0ffee")] = (0, "c0ffee\n")
        answers[("rev-parse", "c0ffee^", "main^{commit}")] = (
            0, "newbase\nnewbase\n" if scenario == "current-at-origin" else "oldbase\nnewbase\n")
        answers[("for-each-ref", "--format=%(contents)", "refs/mortar/squash/b")] = (
            0, "review b\n\n- r2: b work\n\nMortar-Change-Id: kchange\n")
        answers[squash] = (0, json.dumps({"verb": "squash", "ok": True,
                                          "outcome": "nothing-to-squash" if resquashed else "squashed",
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
        assert "mr after-publish refused" in result["zone/b"].error
    if current or resquashed:
        expected = ("pending", "newc0ffee") if scenario == "current-stale" else (None, None)
        assert (result["zone/b"].squash, result["zone/b"].squash_commit) == expected
    mr_calls = [(argv, cwd) for argv, cwd in calls if argv[0] == layer.MR]
    assert mr_calls == [([layer.MR, *args], repo),
                        *([([layer.MR, *squash], repo)] if resquashed or scenario == "current-stale" else [])]

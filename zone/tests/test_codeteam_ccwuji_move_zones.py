"""move_zones under history "ccwuji": the ZIT locks, the one ccwuji after-publish, and the re-squash of a stale squash out."""

import contextlib
import json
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

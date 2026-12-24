# codechi:test rit
"""Rework preserves caller text when remaking a squash."""
import contextlib
import json

import pytest


@pytest.mark.parametrize("message,expected", [
    ("review b\n\n- r2: b work\n\nWuji-Change-Id: kchange\nWuji-Zone: b\n", "review b"),
    ("review b\n\nDoc-Level: docs/SPEC.md minor\n", "review b\n\nDoc-Level: docs/SPEC.md minor"),
    ("review b\n\nDoc-Level: docs/SPEC.md minor\n\n- r2: b work\n\nWuji-Change-Id: kchange\n",
     "review b\n\nDoc-Level: docs/SPEC.md minor"),
    ("review b\n\nWuji-Change-Id: kchange\nDoc-Level: docs/SPEC.md minor\n",
     "review b\n\nWuji-Change-Id: kchange\nDoc-Level: docs/SPEC.md minor"),
    ("review b\n", "review b"),
    ("review b\n\n- r1: a\n- r2: b\n\nWuji-Change-Id: kchange\n", "review b"),
    ("b: 2 requests\n\n- r1: a\n- r2: b\n\nWuji-Change-Id: kchange\nWuji-Zone: b\n", None),
    ("Wuji-Change-Id: kchange\nWuji-Zone: b\n", None),
    ("review b\n\n- r2: b work\n\nFIX-FORWARD: a.py:1 sev 3 (b) test: x\n"
     "Wuji-Change-Id: kchange\nWuji-Zone: b\nWuji-Squash-Of: c0ffee\n",
     "review b\n\nFIX-FORWARD: a.py:1 sev 3 (b) test: x"),
    ("review b\n\n- r1: a\n- r2: b\n\nDoc-Level: docs/SPEC.md minor\n"
     "FIX-FORWARD: a.py:1 sev 3 (b) test: x\nWuji-Change-Id: kchange\n",
     "review b\n\nDoc-Level: docs/SPEC.md minor\nFIX-FORWARD: a.py:1 sev 3 (b) test: x"),
    ("review b\n\nFIX-FORWARD: a.py:1 sev 3 (b) test: x\n- r2: b work\n"
     "Wuji-Change-Id: kchange\nWuji-Zone: b\nWuji-Squash-Of: c0ffee\n",
     "review b\n\nFIX-FORWARD: a.py:1 sev 3 (b) test: x"),
], ids=["trailers", "doc-level", "doc-level-before-trailers", "mixed-paragraph", "one-paragraph", "two-requests",
        "default-subject", "only-trailers", "glued-fix-forward", "doc-level-in-trailers",
        "requests-in-trailers"])
def test_rework_caller_text(wire, ccwuji_case, message, expected):
    repo, calls, answers, run = ccwuji_case
    answers[("for-each-ref", "--format=%(contents)", "refs/wuji/squash/b")] = (0, message)

    def answer_squash(argv, **kwargs):
        if argv[0] == wire.binary and argv[1:3] == ["squash", "b"]:
            answers[tuple(argv[1:])] = (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                                                       "change_id": "kchange", "commit": "newcommit"}))
        return run(argv, **kwargs)

    wire(answer_squash).rework(repo, repo / "b", "main", "zone/b",
                 lock=lambda path: contextlib.nullcontext(), wait=False)
    assert [(argv, cwd) for argv, cwd in calls if argv[0] == wire.binary] == [
        ([wire.binary, "squash", "b", *([f"--message={expected}"] if expected is not None else []),
          "--json", "--actor", "codeteam-land"], repo)
    ]

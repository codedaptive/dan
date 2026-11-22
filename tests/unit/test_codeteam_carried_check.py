"""share/codeteam_carried_check.py (Orc-Codegraph #4653, D559): Stage 2 refuses a landing set that carries another open
work order's unlanded commits, unless that work order is in the set. Unit tests (rule 11): the records and git's
commit lists are fakes; nothing touches a repo."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import codeteam_carried_order
from codeteam_carried_check import carried_check

COMMITS = {"/t/comment": ["c3", "c2", "c1"], "/t/host": ["c2", "c1"], "/t/other": ["c9"]}
# seed-schemaless-comment was cut after host and moved onto host's tip.
OPEN = [(Path("host.json"), {"wo": "host", "tree": "/t/host", "cut": "2026-11-17T09:00:00-06:00"}),
        (Path("other.json"), {"wo": "other", "tree": "/t/other", "cut": "2026-11-17T09:30:00-06:00"}),
        (Path("comment.json"), {"wo": "seed-schemaless-comment", "tree": "/t/comment",
                                "cut": "2026-11-17T10:00:00-06:00"})]


def refusal(names, queued=(), commits=COMMITS, open_records=OPEN):
    """The refusal text for landing these work orders as one set, or None when the set is let through."""
    records = [rec for _, rec in open_records if rec["wo"] in names]
    with patch.object(codeteam_carried_order, "unlanded_commits", lambda tree, landing: commits.get(tree, [])):
        return carried_check(SimpleNamespace(landing="landing"), records, lambda team: open_records,
                             lambda team, wo: wo in queued)


MOVED = {**COMMITS, "/t/host": ["c4", "c2", "c1"]}      # host fixed its Stage 3 finding forward
STAND_IN = (Path("lost.json"), {"wo": "lost", "tree": "/t/lost", "unregistered": True})


@pytest.mark.parametrize("names, queued, commits, open_records, tokens, absent", [
    (["seed-schemaless-comment"], (), COMMITS, OPEN,
     ["host (c2)", "land seed-schemaless-comment --with host"], "other ("),
    (["seed-schemaless-comment", "host"], (), COMMITS, OPEN, None, None),
    (["seed-schemaless-comment"], ("host",), COMMITS, OPEN, ["host is already queued"], "--with"),
    (["host"], (), COMMITS, OPEN, None, None),
    (["other"], (), COMMITS, OPEN, None, None),
    (["host"], (), MOVED, OPEN, None, None),
    (["seed-schemaless-comment"], (), MOVED, OPEN, ["host (c2)"], None),
    (["host"], (), {**MOVED, "/t/lost": ["c8", "c2", "c1"]}, [*OPEN, STAND_IN], ["lost (c2)"], None),
], ids=["carrier-alone-refused", "with-carried-let-through", "carried-queued-waited-for", "own-commits-host",
        "own-commits-other", "moved-host-lands-alone", "moved-host-later-cut-still-refused",
        "stand-in-without-cut-counts-first"])
def test_carried_check(names, queued, commits, open_records, tokens, absent):
    text = refusal(names, queued, commits, open_records)
    if tokens is None:
        assert text is None
        return
    assert all(token in text for token in tokens)
    assert absent is None or absent not in text

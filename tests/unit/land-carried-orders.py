#!/opt/homebrew/bin/python3 -u
"""Stage 2 refuses a landing set that carries another open work order's unlanded commits, unless that work order is in
the set (Orc-Codegraph #4653, D559: an orc work order cut on host's tip landed alone after host bounced at Stage 3, and
took host's commits onto landing with it). A zone unit test of codeteam-land: the records, the queue and git's commit
lists are fakes; nothing touches a repo."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
loader = importlib.machinery.SourceFileLoader("cl_carried", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    loader.exec_module(cl)

COMMITS = {"/t/comment": ["c3", "c2", "c1"], "/t/host": ["c2", "c1"], "/t/other": ["c9"]}
# seed-schemaless-comment was cut after host and moved onto host's tip.
OPEN = [(Path("host.json"), {"wo": "host", "tree": "/t/host", "cut": "2026-11-17T09:00:00-06:00"}),
        (Path("other.json"), {"wo": "other", "tree": "/t/other", "cut": "2026-11-17T09:30:00-06:00"}),
        (Path("comment.json"), {"wo": "seed-schemaless-comment", "tree": "/t/comment",
                                "cut": "2026-11-17T10:00:00-06:00"})]


class Refused(Exception):
    pass


def refuse(msg, code=1):
    raise Refused(msg)


def refusal(names, queued=(), commits=COMMITS):
    """The refusal text for landing these work orders as one set, or None when the set is let through."""
    records = [rec for _, rec in OPEN if rec["wo"] in names]
    with patch.object(cl, "open_records", lambda team: OPEN), \
            patch.object(cl, "unlanded_commits", lambda team, tree: commits.get(tree, [])), \
            patch.object(cl, "entry_path", lambda team, wo: Path(f"{wo}.json") if wo in queued else None), \
            patch.object(cl, "die", refuse):
        try:
            cl.refuse_carried_orders(SimpleNamespace(landing="landing"), records)
        except Refused as stop:
            return str(stop)
    return None


def test_a_work_order_carrying_an_open_ones_commits_is_refused_alone():
    text = refusal(["seed-schemaless-comment"])
    assert text is not None
    assert "host (c2)" in text
    assert "land seed-schemaless-comment --with host" in text
    assert "other (" not in text


def test_landing_it_with_the_carried_work_order_is_let_through():
    assert refusal(["seed-schemaless-comment", "host"]) is None


def test_a_carried_work_order_already_queued_is_waited_for():
    text = refusal(["seed-schemaless-comment"], queued=("host",))
    assert "host is already queued" in text
    assert "--with" not in text


def test_a_work_order_of_its_own_commits_only_is_let_through():
    assert refusal(["host"]) is None
    assert refusal(["other"]) is None


def test_after_host_moves_on_it_lands_alone_and_the_later_cut_one_is_still_refused():
    moved = {**COMMITS, "/t/host": ["c4", "c2", "c1"]}      # host fixed its Stage 3 finding forward
    assert refusal(["host"], commits=moved) is None
    assert "host (c2)" in refusal(["seed-schemaless-comment"], commits=moved)


def test_a_stand_in_record_without_a_cut_time_counts_as_cut_first():
    # wo-retire's record for a tree wo-cut never recorded; a refused retire leaves it open.
    stand_in = (Path("lost.json"), {"wo": "lost", "tree": "/t/lost", "unregistered": True})
    commits = {**COMMITS, "/t/lost": ["c8", "c2", "c1"]}
    with patch.object(sys.modules[__name__], "OPEN", [*OPEN, stand_in]):
        assert "lost (c2)" in refusal(["host"], commits={**commits, "/t/host": ["c4", "c2", "c1"]})


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:          # report every case, then fail once
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)

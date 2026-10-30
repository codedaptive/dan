"""extract.py: build's leak and edited-order refusals, the lead-transcript timestamp reader, and the choice of the
newest landed commit. Fixtures live in tmp_path; git is replaced by a fake, so nothing here reads team-moot or the
source repo."""
import datetime as dt
import json
import os
import subprocess

import pytest

import extract

BASE = "1" * 40
HEAD = "2" * 40
# The case's later commit. Its 7-hex prefix is the shortest abbreviation git prints by default.
LATER = "3abcdef" + "4" * 33
REVIEW_START = "2026-10-29T10:00:00Z"


def _proc(args, stdout="", rc=0):
    return subprocess.CompletedProcess(list(args), rc, stdout, "")


def _epoch(ts: str) -> float:
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()


# ---------------------------------------------------------------- build refusals

def _build_git(*args, check=False):
    """The git calls build makes: commit resolution, ref reachability, blob presence at head."""
    if args[:3] == ("rev-parse", "--verify", "--quiet") and args[3].endswith("^{commit}"):
        sha = args[3][: -len("^{commit}")]
        return _proc(args, sha + "\n") if len(sha) == 40 else _proc(args, rc=1)
    if args[0] == "for-each-ref":
        return _proc(args, "")
    if args[:2] == ("cat-file", "-e"):
        return _proc(args)
    raise AssertionError(f"unexpected git call {args}")


def _build_fixture(tmp_path, monkeypatch, order_text: str, order_mtime: str, brief: str = "review 1111111..2222222"):
    """A one-case selection (clean) over a one-candidate candidates.json, with HERE pointed at tmp_path."""
    root = tmp_path / "rr"
    (root / "answers").mkdir(parents=True)
    (root / "cases").mkdir()
    order = tmp_path / "ledger" / "orders" / "req-x.md"
    order.parent.mkdir(parents=True)
    order.write_text(order_text)
    os.utime(order, (_epoch(order_mtime), _epoch(order_mtime)))
    cand = {
        "agent_id": "a0000000000000001", "transcript": "/tmp/t/agent-a0000000000000001.jsonl",
        "review_start": REVIEW_START, "lane": "Lane", "zone": "packages/x", "request": "req-x",
        "worktree": "/tmp/wt", "order_path": str(order), "base": BASE, "head": HEAD,
        "later_commits": [LATER], "rules_era": "post-6011e06", "brief": brief, "rereview": False, "excluded": "",
    }
    (root / "answers" / "candidates.json").write_text(json.dumps({"candidates": [cand]}))
    sel = {"since": "2026-10-28T18:19Z", "not_selected": [],
           "cases": [{"agent_id": cand["agent_id"], "kind": "clean", "relabel_note": "", "evidence": "fixture"}]}
    (root / "answers" / "selection.json").write_text(json.dumps(sel))
    monkeypatch.setattr(extract, "HERE", str(root))
    monkeypatch.setattr(extract, "git", _build_git)
    return root


def _outputs(root):
    return [p for p in (root / "cases" / "cases.json", root / "answers" / "answers.json", root / "cases" / "cases.md",
                        root / "cases" / "orders" / "cr-01.md") if p.exists()]


def _build(root):
    return extract.main(["build", "--select", str(root / "answers" / "selection.json")])


def test_build_writes_a_clean_case(tmp_path, monkeypatch):
    """Control for the refusals below: the same fixture with a clean order builds."""
    root = _build_fixture(tmp_path, monkeypatch, "Phase 1: do the work.\n", "2026-10-29T09:00:00Z")
    assert _build(root) == 0
    assert len(_outputs(root)) == 4
    assert (root / "cases" / "orders" / "cr-01.md").read_text() == "Phase 1: do the work.\n"
    case = json.loads((root / "cases" / "cases.json").read_text())["cases"][0]
    assert case["order_edited_after_review"] is False


def test_build_refuses_an_order_naming_a_later_commit_by_7_hex(tmp_path, monkeypatch, capsys):
    root = _build_fixture(tmp_path, monkeypatch, f"Rework: see {LATER[:7]} for the fix.\n", "2026-10-29T09:00:00Z")
    assert _build(root) != 0
    assert _outputs(root) == []
    assert "order" in capsys.readouterr().err


def test_build_refuses_an_order_edited_after_the_review(tmp_path, monkeypatch, capsys):
    root = _build_fixture(tmp_path, monkeypatch, "Phase 1: do the work.\n", "2026-10-29T11:00:00Z")
    assert _build(root) != 0
    assert _outputs(root) == []
    assert "edited after" in capsys.readouterr().err


def test_build_refuses_a_brief_naming_a_later_commit_by_7_hex(tmp_path, monkeypatch):
    root = _build_fixture(tmp_path, monkeypatch, "Phase 1.\n", "2026-10-29T09:00:00Z",
                          brief=f"review 1111111..2222222; the fix {LATER[:7]} follows")
    assert _build(root) != 0
    assert _outputs(root) == []


# ---------------------------------------------------------------- lead transcript timestamps

def test_lead_text_stops_at_a_record_whose_timestamp_is_spaced_and_reordered(tmp_path):
    sub = tmp_path / "session" / "subagents"
    sub.mkdir(parents=True)
    early = {"type": "user", "timestamp": "2026-10-29T09:00:00Z", "message": {"content": "EARLY abc1234"}}
    # Valid JSON with a space after the colon and the timestamp not first: the reader parses each record, so key
    # order and spacing do not matter.
    late = '{"message": {"content": "LATE def5678"}, "timestamp" : "2026-10-29T11:00:00.000Z", "type": "assistant"}'
    (sub / "agent-P.jsonl").write_text(json.dumps(early) + "\n" + late + "\n")
    text = extract.lead_text_before({"parentAgentId": "P"}, str(sub / "agent-R.jsonl"), extract.utc(REVIEW_START))
    assert "EARLY abc1234" in text
    assert "LATE" not in text


# ---------------------------------------------------------------- newest landed commit

NEW, OLD = "5" * 40, "6" * 40


def _landing_git(*args, check=False):
    blobs = {f"{HEAD}:f.rs": "b" * 40, f"{NEW}:f.rs": "b" * 40, f"{OLD}:f.rs": "c" * 40}
    times = {NEW: "2000000000", OLD: "1900000000"}
    if args[:3] == ("rev-parse", "--verify", "--quiet") and args[3] in blobs:
        return _proc(args, blobs[args[3]] + "\n")
    if args[:2] == ("show", "-s") and args[-1] in times:
        fmt = args[2]
        if fmt == "--format=%ct":
            return _proc(args, times[args[-1]] + "\n")
        if fmt == "--format=%cI":
            return _proc(args, dt.datetime.fromtimestamp(int(times[args[-1]]), dt.timezone.utc).isoformat() + "\n")
    raise AssertionError(f"unexpected git call {args}")


@pytest.fixture
def landings(monkeypatch):
    monkeypatch.setattr(extract, "git", _landing_git)
    monkeypatch.setattr(extract, "changed_hunks", lambda a, b: [{"file": "f.rs", "lines": "1"}])
    return {"base": BASE, "head": HEAD}


def test_landed_matches_reads_the_newest_of_newest_first_landings(landings):
    # git log lists landings newest first; the newest (NEW) carries head's blob, the older one does not.
    assert extract.landed_matches(landings, [NEW, OLD]) is True


def test_landed_matches_does_not_depend_on_list_order(landings):
    assert extract.landed_matches(landings, [OLD, NEW]) is True

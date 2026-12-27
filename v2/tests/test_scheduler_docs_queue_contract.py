# codechi:test zut
import sys
from pathlib import Path

import pytest

import dan.contracts.test_landing_docs as docs_contract
from dan.testing.scheduler_docs_queue import DocsQueueStandIn

UNIT = Path(__file__).resolve().parents[2] / "tests" / "unit"
sys.path.append(str(UNIT))

import test_landing_docs_landed as land_contract
from landing_cases import ROOT, docs_landed_row, documentation_jobs

ROWS = next(mark.args[1] for mark in land_contract.test_docs_landed.pytestmark
            if mark.name == "parametrize" and mark.args[0] == "steps, expected")


@pytest.mark.parametrize("steps, expected", ROWS)
def test_docs_landed_stand_in(steps, expected):
    land_contract.test_docs_landed(lambda: DocsQueueStandIn(documentation_jobs()), steps, expected)


def test_note_docs_land_stand_in():
    docs_contract.test_note_docs_land(DocsQueueStandIn(documentation_jobs()))


@pytest.mark.parametrize(
    ("done", "expected"),
    next(mark.args[1] for mark in docs_contract.test_docs_folders.pytestmark
         if mark.name == "parametrize" and mark.args[0] == ("done", "expected")),
)
def test_docs_folders_stand_in(done, expected):
    docs_contract.test_docs_folders(DocsQueueStandIn(documentation_jobs()), done, expected)


def test_record_docs_landed_stand_in():
    docs_contract.test_record_docs_landed(DocsQueueStandIn(documentation_jobs()))


def test_land_fix_stand_in():
    stand_in = DocsQueueStandIn(documentation_jobs())
    jobs = documentation_jobs()
    stand_in.land_fix(ROOT, "sqF", "c-fix", "c-review", ROOT / "review.md")
    jobs.note_docs_land(ROOT, "sqF", jobs.record_docs_review(ROOT, "c-review", ROOT / "review.md"), "sqF")
    jobs.record_docs_landed(ROOT, "sqF", "c-fix")

    assert stand_in.pending_docs_jobs(ROOT) == jobs.pending_docs_jobs(ROOT)
    assert stand_in.docs_landed(ROOT) == jobs.docs_landed(ROOT)
    next_job = stand_in.docs_next(ROOT)
    assert {key: next_job[key] for key in ("kind", "commit", "report")} == {
        "kind": "fix", "commit": "c-review", "report": str(ROOT / "review.md"),
    }
    assert stand_in.docs_landed(ROOT) == [docs_landed_row(1, "c-fix", "sqF", "fix", 1)]


@pytest.mark.parametrize(
    "steps",
    [
        pytest.param(
            ([
                ("job", "A", [], ["a"]),
                ("review",),
                ("job", "B", [], ["a"]),
                ("done", 1),
            ], {"kind": "fix", "id": 2, "commit": "c-review", "report": str(ROOT / "review.md"),
                "squash": [], "requests": [], "files": []}),
            id="job-after-fix",
        ),
        pytest.param(
            ([
                ("job", "A", [], ["a"]),
                ("review",),
                ("job", "B", [], ["a"]),
            ], {"id": 1, "squash": ["A"], "requests": [], "files": ["a"]}),
            id="run-stops-at-fix",
        ),
    ],
)
def test_docs_next_stand_in(steps):
    steps, expected = steps
    queue = DocsQueueStandIn(documentation_jobs())
    for step in steps:
        if step[0] == "job":
            queue.append_docs_job(ROOT, step[1], "tip", step[2], step[3])
        elif step[0] == "done":
            queue.docs_done(ROOT, step[1])
        else:
            queue.record_docs_review(ROOT, "c-review", ROOT / "review.md")

    next_stand_in = queue.docs_next(ROOT)
    assert {key: next_stand_in[key] for key in expected} == expected

# codechi:test zut
"""The DocsQueue contract for docs_landed, run against every implementation of the queue."""
from pathlib import Path

import pytest

from dan.landing.documents.jobs import DocumentationJobs
from dan.testing.landing_folders import folder_case

ROOT = Path("/team")
TIME = "1970-01-01T00:01:40Z"


def documentation_jobs():
    ports = folder_case()
    ports.files.ensure_folder(ROOT)
    ports.files.write_text(ROOT / "review.md", "FIX\n")
    return DocumentationJobs(ports.files, ports.clock)


QUEUES = [pytest.param(documentation_jobs, id="DocumentationJobs")]


def row(number, commit, squash, kind, job):
    return {"id": number, "time": TIME, "commit": commit, "squash": squash, "kind": kind, "job": job}


@pytest.mark.parametrize("make_queue", QUEUES)
@pytest.mark.parametrize(
    "steps, expected",
    [
        pytest.param([], [], id="none-landed"),
        pytest.param(
            [("job", "A", ["a"]), ("land", "sqA", 1), ("done", 1), ("landed", "sqA", "c1"), ("job", "B", ["b"]),
             ("land", "sqB", 2), ("done", 2), ("landed", "sqB", "c2")],
            [row(1, "c1", "sqA", "docs", 1), row(2, "c2", "sqB", "docs", 2)],
            id="docs-commits-in-order",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("land", "sqA", 1), ("landed", "sqA", "c1")],
            [row(1, "c1", "sqA", "docs", 1)],
            id="published-before-docs-done",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("land", "sqA", 1), ("done", 1), ("landed", "sqA", "c1"), ("review", "c1"),
             ("land", "sqF", 2), ("done", 2), ("landed", "sqF", "c2")],
            [row(1, "c1", "sqA", "docs", 1), row(2, "c2", "sqF", "fix", 2)],
            id="fix-commit",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("land", "sqA", 1), ("done", 1), ("job", "B", ["b"]), ("land", "sqB", 2), ("done", 2),
             ("landed", "sqA", "c1"), ("landed", "sqB", "c2")],
            [row(1, "c1", "sqA", "docs", 1), row(2, "c2", "sqB", "docs", 2)],
            id="closed-before-published",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("job", "B", ["a"]), ("land", "sqA", 2), ("landed", "sqA", "c1"), ("done", 2),
             ("review", "c1"), ("land", "sqF", 3), ("landed", "sqF", "c2"), ("done", 3), ("job", "C", ["b"]),
             ("land", "sqC", 4), ("landed", "sqC", "c3")],
            [row(1, "c1", "sqA", "docs", 2), row(2, "c2", "sqF", "fix", 3), row(3, "c3", "sqC", "docs", 4)],
            id="coalesced-published-before-docs-done",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("done", 1), ("job", "B", ["a"]), ("job", "C", ["a"]), ("land", "sqB", 3),
             ("landed", "sqB", "c2"), ("done", 3), ("review", "c2"), ("land", "sqF", 4), ("landed", "sqF", "c3")],
            [row(1, "c2", "sqB", "docs", 3), row(2, "c3", "sqF", "fix", 4)],
            id="done-history-before-first-landed",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("done", 1), ("landed", "sqX", "c1")],
            [row(1, "c1", "sqX", "docs", None)],
            id="landed-without-docs-land-note",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("job", "B", ["a"]), ("land", "sqA", 1), ("landed", "sqA", "c1"), ("done", 1)],
            [row(1, "c1", "sqA", "docs", 1)],
            id="same-file-job-published-while-the-seat-works",
        ),
        pytest.param(
            [("job", "A", ["a"]), ("land", "sqA", None), ("landed", "sqA", "c1")],
            [row(1, "c1", "sqA", "docs", None)],
            id="docs-land-without-job",
        ),
    ],
)
def test_docs_landed(make_queue, steps, expected):
    queue = make_queue()
    for step in steps:
        if step[0] == "job":
            queue.append_docs_job(ROOT, step[1], "tip", ["r"], step[2])
        elif step[0] == "done":
            queue.docs_done(ROOT, step[1])
        elif step[0] == "review":
            queue.record_docs_review(ROOT, step[1], ROOT / "review.md")
        elif step[0] == "land":
            queue.note_docs_land(ROOT, step[1], step[2])
        else:
            queue.record_docs_landed(ROOT, step[1], step[2])
    assert queue.docs_landed(ROOT) == expected

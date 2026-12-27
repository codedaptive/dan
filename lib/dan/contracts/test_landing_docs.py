# codechi:test zit
"""Landing documentation notes, jobs and landed commits agree."""

from pathlib import Path

import pytest


def test_note_docs_land(landing_docs):
    root = Path("/team")
    landing_docs.note_docs_land(root, "sq-1", None, "wo-a")
    landing_docs.record_docs_landed(root, "sq-1", "c-1")
    assert landing_docs.docs_folders(root) == [{"wo": "wo-a", "squash": "sq-1", "commit": "c-1"}]


@pytest.mark.parametrize(
    ("done", "expected"),
    [
        (1, [{"wo": "wo-a", "squash": "sq-a", "commit": "c-a"}]),
        (2, [
            {"wo": "wo-a", "squash": "sq-a", "commit": "c-a"},
            {"wo": "wo-b", "squash": "sq-b", "commit": "c-b"},
        ]),
    ],
)
def test_docs_folders(landing_docs, done, expected):
    root = Path("/team")
    landing_docs.append_docs_job(root, "sq-a", "job-a", [], [])
    landing_docs.append_docs_job(root, "sq-b", "job-b", [], [])
    landing_docs.docs_done(root, done)
    landing_docs.note_docs_land(root, "sq-a", 1, "wo-a")
    landing_docs.note_docs_land(root, "sq-b", 2, "wo-b")
    landing_docs.note_docs_land(root, "sq-c", None, "wo-c")
    landing_docs.record_docs_landed(root, "sq-a", "c-a")
    landing_docs.record_docs_landed(root, "sq-b", "c-b")
    assert landing_docs.docs_folders(root) == expected


def test_record_docs_landed(landing_docs):
    root = Path("/team")
    landing_docs.note_docs_land(root, "sq-x", None, "wo-x")
    assert landing_docs.record_docs_landed(root, "sq-x", "c-x") == 1
    assert landing_docs.record_docs_landed(root, "sq-y", "c-y") == 2

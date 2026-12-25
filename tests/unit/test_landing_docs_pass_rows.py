# codechi:test zut
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.docs_pass import publication
from landing_cases import memory


@pytest.mark.parametrize("row, expected", [
    pytest.param(
        {"time": "t", "change_id": "A", "zone": "orc"},
        [{"time": "t", "wo": "A", "zone": "orc", "hash": "c1", "docs": ["d/SPEC.md"],
          "together": [], "entry": "squash subject s1"}],
        id="merge-found-by-change-and-zone",
    ),
    pytest.param(
        {"time": "t", "change_id": "A", "zone": "runtime"},
        [{"time": "t", "wo": "A", "zone": "runtime", "hash": "c2", "docs": ["d/SPEC.md"],
          "together": [], "entry": "squash subject s3"}],
        id="older-merge-of-same-change-in-other-zone",
    ),
    pytest.param({"time": "t", "change_id": "B", "zone": "land"}, [], id="dropped-zone-prefix"),
    pytest.param(
        {"time": "t", "change_id": "C", "zone": "runtime", "landed": "s2"},
        [{"time": "t", "wo": "C", "zone": "runtime", "hash": "s2", "docs": ["d/SPEC.md"],
          "together": [], "entry": "squash subject s2"}],
        id="single-parent-subject",
    ),
])
def test_published_doc_rows(monkeypatch, row, expected):
    ports = memory()
    ports.emit, ports.stderr = Mock(), Mock()
    team = SimpleNamespace(repo=Path("/r"))

    def out(ports, repo, *args):
        return {
            ("log", "--first-parent", "--merges", "--format=%H %s", "target"):
                "c1 land A (orc/rwt-docs-x)\nc2 land A (runtime)\nc3 land B (zone/land)",
            ("rev-parse", "c1^1"): "p",
            ("rev-parse", "c2^1"): "p",
            ("rev-parse", "s2^1"): "p",
            ("diff", "--name-only", "p", "c1"): "f.py",
            ("diff", "--name-only", "p", "c2"): "f.py",
            ("log", "-1", "--format=%P", "c2"): "p s3",
            ("log", "-1", "--format=%s", "s3"): "squash subject s3",
            ("diff", "--name-only", "p", "s2"): "f.py",
            ("log", "-1", "--format=%P", "c1"): "p s1",
            ("log", "-1", "--format=%P", "s2"): "p",
            ("log", "-1", "--format=%s", "c1"): "land A (orc/rwt-docs-x)",
            ("log", "-1", "--format=%s", "s1"): "squash subject s1",
            ("log", "-1", "--format=%s", "s2"): "squash subject s2",
        }[args]

    monkeypatch.setattr(publication, "out", out)
    monkeypatch.setattr(publication, "zone_docs", lambda *args: {})
    monkeypatch.setattr(publication, "stated_levels", lambda *args: ({}, None))
    monkeypatch.setattr(publication, "api_range_delta", lambda *args: {})
    monkeypatch.setattr(publication, "judged_docs", lambda *args: (["d/SPEC.md"], []))
    assert publication.published_doc_rows(ports, team, [row], "target") == expected

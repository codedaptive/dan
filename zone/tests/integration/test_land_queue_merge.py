# codechi:test zit
"""merge_checked_base reruns a zone's unit tests after a base merge only when the merge brought in a file of that zone
that is not a document (Orc-Moot #4378, D490): a merge whose zone files are all documents (a promote's docs stamp
rewriting AGENTS.md inside a package) runs nothing, as a docs-only landing runs nothing. git and test_units are
faked; no repo, no process."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue.merge import merge_checked_base
from dan.landing.queue import merge as queue_merge
from dan.testing.landing_jobs import isolate
from dan.testing.landing_folders import folder_case
from dan.fakes.team import RequestTeam


def team(ports, suffixes=None):
    cfg = {} if suffixes is None else {"docs_only_suffixes": suffixes}
    owner = RequestTeam(ports)
    owner.zones = {"GLK": ["packages/kits/GeniusLocusKit"], "Other": ["packages/kits/Other"]}
    owner.m = {"land": cfg}
    return owner


def merge(merged_files, t=None, only_docs=None, test=True):
    """Run merge_checked_base with the merge bringing in merged_files; the paths test_units was called for."""
    rec = {"wo": "w1", "zone": "GLK", "tree": "/tree", "files": ["packages/kits/GeniusLocusKit/Sources/a.swift"]}
    heads = iter(["before", "after"])

    def out(tree, *args):
        if args[:1] == ("rev-parse",):
            return next(heads)
        if args[:2] == ("diff", "--name-only"):
            return "\n".join(merged_files)
        raise AssertionError(f"unexpected git call {args}")
    units = Mock()
    ports = folder_case()
    ports.out = out
    ports.git = Mock(return_value=SimpleNamespace(returncode=0))
    ports.work_order_files = lambda *_: rec['files']
    ports.test_units = units
    ports.merge_failure = Mock(side_effect=AssertionError)
    merge_checked_base(team(ports, t), rec, 'integration', only_docs, test, ports=ports)
    return units.call_count


@pytest.mark.parametrize("files,suffixes,only_docs,run_tests,expected", [
    pytest.param(["packages/kits/GeniusLocusKit/AGENTS.md", "packages/kits/GeniusLocusKit/docs/guide.md"],
                 None, None, True, 0, id="documents"),
    pytest.param(["packages/kits/GeniusLocusKit/AGENTS.md", "packages/kits/GeniusLocusKit/Sources/b.swift"],
                 None, None, True, 1, id="code"),
    pytest.param(["packages/kits/Other/Sources/c.swift"], None, None, True, 0, id="other-zone"),
    pytest.param(["packages/kits/GeniusLocusKit/notes.txt"], [".md", ".txt"], None, True, 0, id="custom-suffix"),
    pytest.param(["packages/kits/GeniusLocusKit/notes.txt"], None, None, True, 1, id="default-suffix"),
    pytest.param(["packages/kits/GeniusLocusKit/Sources/b.swift"], None, "docs-only", True, 0, id="docs-order"),
    pytest.param(["packages/kits/GeniusLocusKit/Sources/b.swift"], None, None, False, 0, id="no-test"),
])
def test_merge_checked_base(files, suffixes, only_docs, run_tests, expected):
    assert merge(files, suffixes, only_docs, run_tests) == expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_merge, 'git', 'merge_failure', 'out', 'test_units', 'work_order_files')

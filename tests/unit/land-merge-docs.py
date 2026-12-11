#!/opt/homebrew/bin/python3 -u
"""merge_checked_base reruns a zone's unit tests after a base merge only when the merge brought in a file of that zone
that is not a document (Orc-Moot #4378, D490): a merge whose zone files are all documents (a promote's docs stamp
rewriting AGENTS.md inside a package) runs nothing, as a docs-only landing runs nothing. git and test_units are
faked; no repo, no process."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_merge_docs")


def team(suffixes=None):
    cfg = {} if suffixes is None else {"docs_only_suffixes": suffixes}
    return SimpleNamespace(zones={"GLK": ["packages/kits/GeniusLocusKit"], "Other": ["packages/kits/Other"]},
                           integration="integration", c=lambda key, default: cfg.get(key, default))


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
    with patch.object(cl, "out", side_effect=out), \
            patch.object(cl, "git", return_value=SimpleNamespace(returncode=0)), \
            patch.object(cl, "work_order_files", return_value=rec["files"]), \
            patch.object(cl, "test_units") as units:
        cl.merge_checked_base(t or team(), rec, "integration", only_docs, test)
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
    assert merge(files, team(suffixes), only_docs, run_tests) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

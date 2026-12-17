# codechi:test rit
"""Ownership outcomes through the public checker; both original manifests are retained."""
import pytest


@pytest.mark.parametrize("kind,files,status,expected,summary", [
    ("matrix", ["missing.py"], 1, ["UNOWNED missing.py"], None),
    ("matrix", ["pkg/deep/a.py"], 1, ["OWNED-TWICE pkg/deep/a.py zeta,alpha"], None),
    ("matrix", ["orchestrator/a.py"], 0, [], None),
    ("matrix", ["lib/dan/landing/x/y.py", "lib/dan/landing/session/a.py"], 1,
     ["UNOWNED lib/dan/landing/session/a.py"], None),
    ("matrix", ["v2/sub/a.py"], 0, [], None),
    ("matrix", ["shared/a.py"], 1, ["OWNED-TWICE shared/a.py orchestrator,zeta"], None),
    ("matrix", ["z-missing", "pkg/deep/a.py", "a-missing"], 1,
     ["UNOWNED a-missing", "OWNED-TWICE pkg/deep/a.py zeta,alpha", "UNOWNED z-missing"], None),
    ("matrix", ["pkg", "v2", "single.py"], 0, [], None),
    ("cli", ["v2/a.py", "orchestrator/a.py", "solo.py"], 0, [],
     "owners_check: 3 files, 0 unowned, 0 owned twice"),
    ("cli", ["missing.py", "pkg/deep/a.py", "solo.py"], 1,
     ["UNOWNED missing.py", "OWNED-TWICE pkg/deep/a.py zeta,alpha"],
     "owners_check: 3 files, 1 unowned, 1 owned twice"),
], ids=["missing", "overlap", "orchestrator", "excluded-session", "zone-folder", "orchestrator-overlap",
        "ordered-problems", "exact-paths", "cli-good", "cli-bad"])
def test_owners_check(kind, files, status, expected, summary, owners_check, capsys):
    assert owners_check(kind, files) == status
    output = capsys.readouterr().out
    assert output.splitlines()[:-1] == expected
    if summary is not None:
        assert output == "\n".join([*expected, summary]) + "\n"

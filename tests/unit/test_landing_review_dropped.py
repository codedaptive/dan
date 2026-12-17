# codechi:test zut
"""Stage 3: a work order whose reviewer findings were all dropped lands with no new commit; one with a finding
still open is refused until something is committed (Orc-Tessera #3816, Orc-Aimodel #3813). Git and findings are
faked; nothing touches a repo."""
from unittest.mock import patch

import pytest
from dan.landing.review import rereview
from dan.testing.landing_review import review_case

REC = {"wo": "w1", "tip": "t" * 40}
PREVIOUS = {"reviewers": {"Kong": "findings"}, "seen": {"Kong": ["t" * 40]}}


def finding(state, by="Kong", wo="w1", fid="f#1"):
    return {"id": fid, "state": state, "by": by, "also": [], "wos": [wo]}


@pytest.mark.parametrize("findings,new,previous,expected", [
    pytest.param([finding("dropped"), finding("dropped", fid="f#2")], [[]], PREVIOUS, {}, id="all-dropped"),
    pytest.param([finding("dropped"), finding("open", fid="f#2")], [[]], PREVIOUS, None, id="open"),
    pytest.param([finding("dropped"), finding("open", by="Perkins", fid="p#1")], [[]], PREVIOUS, None, id="other-reviewer"),
    pytest.param([finding("dropped"), finding("open", wo="w2", fid="f#9")], [[]], PREVIOUS, {}, id="other-order"),
    pytest.param([finding("open")], [["n" * 40]], PREVIOUS, {"Kong": ["n" * 40]}, id="new-commit"),
    pytest.param([finding("open")], [[], ["c" * 40]], dict(PREVIOUS, tip="o" * 40),
                 {"Kong": ["c" * 40]}, id="merge-only"),
    pytest.param([finding("open")], [[]], dict(PREVIOUS, tip=REC["tip"]), None, id="same-tip"),
])
def test_reviewer_ranges(shared_files, findings, new, previous, expected):
    team, ports = review_case(shared_files)
    ports.save_record(team.dir / "findings" / "f.json", findings)
    with patch.object(rereview, "own_commits", side_effect=new):
        if expected is None:
            with pytest.raises(SystemExit) as refused:
                rereview.reviewer_ranges(team, REC, previous, ["Kong"], ports=ports)
            assert refused.value.code == 3
        else:
            assert rereview.reviewer_ranges(team, REC, previous, ["Kong"], ports=ports) == expected

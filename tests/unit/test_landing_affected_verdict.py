import pytest


@pytest.mark.parametrize("reasons,missing,refusal", [
    ([], [], None),
    ([{"kind": "unresolved", "detail": "1354 unresolved references named join.py, sys, +65 more"}], [], "resolution rules"),
    ([{"kind": "cut-short", "detail": "cut short by depth 1000"}], [], "owner: Ting"),
    ([{"kind": "not-indexed", "detail": "4 files not in the index"}], [], None),
    ([{"kind": "not-indexed", "detail": "4 files not in the index"}], ["app/new.py"], "app/new.py (owner: Ting)"),
    ([{"kind": "dynamic", "detail": "dynamic dispatch can reach prove"}], [], None),
], ids=["complete", "unresolved-stops", "cut-short", "not-indexed-elsewhere", "not-indexed-input", "dynamic"])
def test_affected_verdict(reasons, missing, refusal):
    from dan.landing.folders.affected_verdict import affected_verdict

    answer = affected_verdict(reasons, missing)
    if refusal is None:
        assert answer is None
    else:
        assert refusal in answer

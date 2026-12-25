# codechi:test zut
from pathlib import Path

import pytest

from loop_support import docs_review_steps


def started(st):
    return [(key, rec["previous_address"]) for key, rec in st.items() if "address" in rec]


@pytest.mark.parametrize("case,land", [
    pytest.param("fix-then-docs", {"docs_review": True}, id="fix-then-docs"),
    pytest.param("fix-last", {"docs_review": True}, id="fix-last"),
    pytest.param("fix-and-docs", {"docs_review": True}, id="fix-and-docs"),
])
def test_docs_review(tmp_path, monkeypatch, case, land):
    steps, ctx = docs_review_steps(tmp_path, monkeypatch, case, land)
    sent, store, st, record, key = ctx.sent, ctx.store, ctx.st, ctx.record, ctx.key
    if case == "fix-and-docs":
        assert started(st) == [("docs-review", None)]
        assert st["_docs_review"]["high_water"] == 1
        return
    assert started(st) == [] and sent == [] and store.rows == {}
    if case == "fix-then-docs":
        next(steps)
        assert started(st) == [] and sent == [] and store.rows == {}
        record.assert_not_called()
        assert st["_docs_review"]["high_water"] == 1
    next(steps)
    assert started(st) == [("docs-review", None)]
    assert sent == []
    next(steps)
    assert len(store.rows) == 1
    first = store.rows[1]
    assert (first["kind"], first["target"], first["state"]) == ("REQUEST", key, "delivered")
    report = tmp_path / "land" / "docs-review" / "c0ffee1.md"
    assert all(token in first["body"] for token in ("c0ffee1", "sq1", str(report)))
    assert [address for address, _ in sent] == [st[key]["address"]]
    assert all(token in sent[0][1] for token in ("c0ffee1", "sq1", str(report)))
    next(steps)
    assert len(store.rows) == 1 and len(sent) == 1
    record.assert_not_called()
    next(steps)
    record.assert_called_once()
    root_arg, commit_arg, report_arg = record.call_args.args
    assert root_arg == tmp_path and commit_arg == "c0ffee1" and Path(report_arg) == report
    next(steps)
    assert started(st) == [("docs-review", None)]
    assert st["_docs"] == {"sentinel": "untouched"}
    record.assert_called_once()
    if case == "fix-last":
        assert st["_docs_review"]["high_water"] == 2
    assert len(store.rows) == 1 and len(sent) == 1

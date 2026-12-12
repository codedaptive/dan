from pathlib import Path

import pytest

from conftest import integration_module
from test_scheduler_docs_review_scenario import docs_review_scenario  # noqa: F401


pytestmark = integration_module


@pytest.mark.parametrize("case,land", [
    pytest.param("fix-then-docs", {"docs_review": True}, id="fix-then-docs"),
    pytest.param("fix-last", {"docs_review": True}, id="fix-last"),
    pytest.param("fix-and-docs", {"docs_review": True}, id="fix-and-docs"),
])
def test_docs_review(tmp_path, docs_review_scenario, case, land):
    steps = docs_review_scenario(case, land)
    ctx = next(steps)
    herdr, store, st, record, key = ctx.herdr, ctx.store, ctx.st, ctx.record, ctx.key
    if case == "fix-and-docs":
        assert len(herdr.runs) == 1
        assert herdr.runs[0][0] == "p-docs-review"
        assert st["_docs_review"]["high_water"] == 1
        return
    assert herdr.runs == [] and herdr.prompts == [] and store.rows == {}
    if case == "fix-then-docs":
        next(steps)
        assert herdr.runs == [] and herdr.prompts == [] and store.rows == {}
        record.assert_not_called()
        assert st["_docs_review"]["high_water"] == 1
    next(steps)
    assert len(herdr.runs) == 1
    assert herdr.runs[0][0] == "p-docs-review"
    assert herdr.prompts == []
    next(steps)
    assert len(store.rows) == 1
    first = store.rows[1]
    assert (first["kind"], first["target"], first["state"]) == ("REQUEST", key, "delivered")
    report = tmp_path / "land" / "docs-review" / "c0ffee1.md"
    assert all(token in first["body"] for token in ("c0ffee1", "sq1", str(report)))
    assert len(herdr.prompts) == 1 and herdr.prompts[0][0] == key
    assert all(token in herdr.prompts[0][1] for token in ("c0ffee1", "sq1", str(report)))
    next(steps)
    assert len(store.rows) == 1 and len(herdr.prompts) == 1
    record.assert_not_called()
    next(steps)
    record.assert_called_once()
    root_arg, commit_arg, report_arg = record.call_args.args
    assert root_arg == tmp_path and commit_arg == "c0ffee1" and Path(report_arg) == report
    next(steps)
    assert len(herdr.runs) == 1
    assert st["_docs"] == {"sentinel": "untouched"}
    record.assert_called_once()
    if case == "fix-last":
        assert st["_docs_review"]["high_water"] == 2
    assert len(store.rows) == 1 and len(herdr.prompts) == 1

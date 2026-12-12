from pathlib import Path

import pytest

from conftest import integration_module
from test_scheduler_docs_review_scenario import docs_review_scenario  # noqa: F401


pytestmark = integration_module


@pytest.mark.parametrize("case,land", [
    pytest.param("one-commit", {"docs_review": True}, id="one-commit"),
    pytest.param("setting-off", {"docs_review": False}, id="setting-off-false"),
    pytest.param("setting-off", {}, id="setting-off-missing"),
    pytest.param("second-waits", {"docs_review": True}, id="second-waits"),
    pytest.param("custom-seat", {"docs_review": True}, id="custom-seat"),
    pytest.param("history-skipped", {"docs_review": True}, id="history-skipped"),
    pytest.param("reader-missing", {"docs_review": True}, id="reader-missing"),
    pytest.param("reader-missing-off", {"docs_review": False}, id="reader-missing-off"),
])
def test_docs_review(tmp_path, docs_review_scenario, case, land):
    steps = docs_review_scenario(case, land)
    ctx = next(steps)
    herdr, store, st, record, key = ctx.herdr, ctx.store, ctx.st, ctx.record, ctx.key
    if case in ("setting-off", "reader-missing", "reader-missing-off"):
        assert herdr.runs == []
        assert herdr.prompts == []
        assert store.rows == {}
        record.assert_not_called()
        if case == "reader-missing":
            assert len(ctx.logs) == 1
        if case == "reader-missing-off":
            assert ctx.logs == []
        return

    if case == "history-skipped":
        assert herdr.runs == []
        assert herdr.prompts == [] and store.rows == {}
        record.assert_not_called()
        next(steps)
        assert herdr.runs == []
        assert herdr.prompts == [] and store.rows == {}
        record.assert_not_called()
        next(steps)
        assert len(store.rows) == 1 and len(herdr.prompts) == 1
        assert store.rows[1]["kind"] == "REQUEST" and store.rows[1]["target"] == "docs-review"
        assert "c0ffee3" in store.rows[1]["body"]
        return

    assert herdr.runs == [] and herdr.prompts == [] and store.rows == {}
    next(steps)
    assert len(herdr.runs) == 1
    assert herdr.runs[0][0] == ("p-reviewer-b" if case == "custom-seat" else "p-docs-review")
    assert herdr.prompts == []
    next(steps)
    assert len(store.rows) == 1
    first = store.rows[1]
    assert (first["kind"], first["target"], first["state"]) == ("REQUEST", key, "delivered")
    report = tmp_path / "land" / "docs-review" / "c0ffee1.md"
    assert all(token in first["body"] for token in ("c0ffee1", "sq1", str(report)))
    assert len(herdr.prompts) == 1 and herdr.prompts[0][0] == key
    assert all(token in herdr.prompts[0][1] for token in ("c0ffee1", "sq1", str(report)))
    if case == "custom-seat":
        assert all(pane != "p-docs-review" for pane, _ in herdr.runs)
        assert all(target != "docs-review" for target, _ in herdr.prompts)
        assert all(row["target"] != "docs-review" for row in store.rows.values())
    next(steps)
    assert len(store.rows) == 1 and len(herdr.prompts) == 1
    record.assert_not_called()
    next(steps)
    record.assert_called_once()
    if case == "second-waits":
        assert len(store.rows) == 1
    root_arg, commit_arg, report_arg = record.call_args.args
    assert root_arg == tmp_path and commit_arg == "c0ffee1" and Path(report_arg) == report
    next(steps)
    assert len(herdr.runs) == 1
    assert st["_docs"] == {"sentinel": "untouched"}
    record.assert_called_once()
    if case in ("one-commit", "custom-seat"):
        assert len(store.rows) == 1 and len(herdr.prompts) == 1
    else:
        assert len(store.rows) == 2 and len(herdr.prompts) == 2
        second = store.rows[2]
        assert (second["kind"], second["target"], second["state"]) == ("REQUEST", "docs-review", "delivered")
        second_report = tmp_path / "land" / "docs-review" / "c0ffee2.md"
        assert all(token in second["body"] for token in ("c0ffee2", "sq2", str(second_report)))
        assert herdr.prompts[1][0] == "docs-review"

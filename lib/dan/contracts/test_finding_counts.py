import copy

import pytest

pytest_plugins = ["dan.contracts.program.test_finding_counts"]

FINDING = {"id": "W1#1", "kind": "bug", "by": "Adams", "what": "Reason: code-wrong", "receipt": "none"}
SENT = {"findings": [{"kind": "bug", "what": "Reason: code-wrong"}]}
REVIEW = {"findings": [{"reason": "code-wrong"}]}


@pytest.mark.parametrize("args,options,receipts,g2", [
    pytest.param((), {}, False, (), id="defaults"),
    pytest.param((True,), {}, True, (), id="positional-receipts"),
    pytest.param((), {"g2": [REVIEW, REVIEW]}, False, [REVIEW, REVIEW], id="explicit-g2"),
    pytest.param((), {"receipts": True, "g2": [REVIEW]}, True, [REVIEW], id="receipts-and-g2"),
])
def test_finding_counts(native, finding_counts, args, options, receipts, g2):
    findings, sent_back = [FINDING, FINDING], [SENT, SENT]
    supplied = copy.deepcopy((findings, sent_back, receipts, g2))

    result = finding_counts(findings, sent_back, *args, **options)

    assert native.calls == [supplied]
    assert result is native.answer
    assert result == {"total": 7, "kind": {"bug": 4}}

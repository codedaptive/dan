# codechi:test zut
import pytest

from dan.model.policy_fault import PolicyFault


@pytest.mark.parametrize("record,expected", [
    pytest.param(None, "absent", id="absent"),
    pytest.param({"history": []}, "no-close", id="empty-history"),
    pytest.param({"history": [{"event": {"step": {"cut": {}}}, "evidence": ["seed"]}]},
                 "no-close", id="cut-only"),
    pytest.param({"history": [{"event": {"step": {"close": {}, "cut": {}}}, "evidence": ["wrong"]}]},
                 "no-close", id="non-singleton-step"),
    pytest.param({"history": [
        {"event": {"step": {"close": {}}}, "evidence": ["one"]},
        {"event": {"step": {"close": {}}}, "evidence": ["two"]},
    ]}, "ambiguous-close", id="ambiguous"),
    pytest.param({"history": [{"event": {"step": {"close": {}}}}]}, "malformed", id="missing-evidence"),
    pytest.param({"history": [{"event": {"step": {"close": {}}}, "evidence": "one"}]},
                 "malformed", id="non-list"),
    pytest.param({"history": [{"event": {"step": {"close": {}}}, "evidence": ("one",)}]},
                 "malformed", id="tuple-of-strings"),
    pytest.param({"history": [{"event": {"step": {"close": {}}}, "evidence": ["one", 2]}]},
                 "malformed", id="mixed-types"),
    pytest.param({"history": [{"event": {"step": {"close": {}}}, "evidence": []}]},
                 "malformed", id="empty-evidence"),
    pytest.param({"state": "cut", "id": None, "results": [{"evidence": ["proof"]}],
                  "evidence": ["seed", "third", "first", "second"], "history": [
                      {"event": {"step": {"cut": {}}}, "evidence": ["seed"]},
                      {"event": {"step": {"close": {}, "cut": {}}}, "evidence": ["wrong"]},
                      {"event": {"step": {"close": {}}}, "evidence": ["third", "first", "second"]},
                  ]}, ("third", "first", "second"), id="ordered-three-independent-of-other-fields"),
    pytest.param({"history": [{"event": {"step": {"close": {}}}, "evidence": ["only"]}]},
                 ("only",), id="one-id"),
])
def test_parse_close_evidence(record, expected):
    from dan.model.parse_close_evidence import parse_close_evidence

    if isinstance(expected, str):
        with pytest.raises(PolicyFault) as error:
            parse_close_evidence(record)
        assert error.value.outcome == expected
    else:
        assert parse_close_evidence(record) == expected

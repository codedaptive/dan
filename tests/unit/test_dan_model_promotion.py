# codechi:test zut
import pytest

from dan.model.policy_fault import PolicyFault
from dan.model.promotion import Evaluation


@pytest.mark.parametrize("answer,expected", [
    pytest.param(
        {"eligible": False, "requirements": [], "missing": ["missing-item"], "failed": ["failed-item"],
         "held": ["held-item"], "stale": ["stale-item"]},
        Evaluation(False, (), ("missing-item",), ("failed-item",), ("held-item",), ("stale-item",), ()),
        id="distinct-status-lists",
    ),
    pytest.param(
        {"eligible": True, "state": "withdrawn", "requirements": [], "missing": [], "failed": [],
         "held": [], "stale": []},
        "withdrawn",
        id="withdrawn-state",
    ),
    pytest.param({"ok": True, "eligible": "yes"}, None, id="eligible-not-bool"),
    pytest.param({"ok": True}, None, id="eligible-missing"),
])
def test_from_answer(answer, expected):
    if expected is None:
        with pytest.raises(PolicyFault) as error:
            Evaluation.from_answer(answer)
        assert error.value.outcome == "unreadable-json"
        return
    if isinstance(expected, str):
        assert Evaluation.from_answer(answer).state == expected
        return
    assert Evaluation.from_answer(answer) == expected
    assert Evaluation.from_answer(answer).state is None

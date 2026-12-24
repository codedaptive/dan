# codechi:test zut

import pytest
from dan.runtime.question import Question


@pytest.mark.parametrize("verb,action,refusal", [
    pytest.param("ask", "read-write", None, id="ask-allowed"),
    pytest.param("ask", "read-write", "write rule", id="ask-refused"),
    pytest.param("answered", "read-write", None, id="answered-allowed"),
    pytest.param("answered", "read-write", "write rule", id="answered-refused"),
    pytest.param("withdraw", "read-write", None, id="withdraw-allowed"),
    pytest.param("withdraw", "read-write", "write rule", id="withdraw-refused"),
    pytest.param("list", "read", None, id="list-allowed"),
    pytest.param("list", "read", "read rule", id="list-refused"),
    pytest.param("check", "read", None, id="check-allowed"),
    pytest.param("check", "read", "read rule", id="check-refused"),
])
def test_question_require_access(runtime_session, capsys, verb, action, refusal):
    calls = []

    def check(scope, kind, requested, *, target=None, agent=None):
        calls.append((scope, kind, requested, target, agent))
        return refusal

    question = Question(runtime_session.ports)
    if refusal is None:
        assert question.require_access(verb, check) is None
    else:
        with pytest.raises(SystemExit) as error:
            question.require_access(verb, check)
        assert error.value.code == 2
    assert calls == [("repo", "questions", action, None, None)]
    captured = capsys.readouterr()
    assert captured.out == ""
    if refusal is None:
        assert captured.err == ""
    else:
        assert f"codeteam-question: {verb} refused: {refusal}" in captured.err

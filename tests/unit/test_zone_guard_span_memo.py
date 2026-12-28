# codechi:test zut
import pytest

from dan.hooks.words.span_memo import SpanMemo


@pytest.mark.parametrize("kept_held,query_held,query_place,expected", [
    pytest.param(None, None, (8, False, True, False), (["span"], 16, [(12, "EOF", True, False)], True), id="any-hit"),
    pytest.param([(10, "TAG", False, True)], [(10, "TAG", False, True)], (8, False, True, False),
                 (["span"], 16, [(12, "EOF", True, False)], True), id="held-hit"),
    pytest.param(None, [(10, "TAG", False, True)], (8, False, True, False), None, id="any-vs-held"),
    pytest.param([(10, "TAG", False, True)], None, (8, False, True, False), None, id="held-vs-any"),
    pytest.param(None, None, (9, False, True, False), None, id="unknown-place"),
])
def test_recall(kept_held, query_held, query_place, expected):
    memo = SpanMemo(20)
    memo.keep((8, False, True, False), kept_held, (["span"], 16, [(12, "EOF", True, False)], True))
    assert memo.recall(query_place, query_held) == expected


@pytest.mark.parametrize("at,held,shifted_held,expected", [
    pytest.param(5, None, None, (["span"], 14, [(10, "EOF", True, False)], True), id="cut-p-minus-3"),
    pytest.param(6, None, None, (["span"], 14, [(10, "EOF", True, False)], True), id="cut-p-minus-2"),
    pytest.param(7, None, None, None, id="cut-p-minus-1"),
    pytest.param(8, None, None, None, id="cut-at-p"),
    pytest.param(5, [(3, "TAG", False, True)], [(1, "TAG", False, True)], None, id="held-before-cut"),
    pytest.param(5, [(7, "TAG", False, True)], [(5, "TAG", False, True)],
                 (["span"], 14, [(10, "EOF", True, False)], True), id="held-after-cut"),
])
def test_cut(at, held, shifted_held, expected):
    memo = SpanMemo(20)
    memo.keep((8, False, True, False), held, (["span"], 16, [(12, "EOF", True, False)], True))
    memo.cut(at)
    assert memo.recall((6, False, True, False), shifted_held) == expected
    assert memo.recall((8, False, True, False), shifted_held) is None


@pytest.mark.parametrize("cuts_before,cuts_after,expected", [
    pytest.param([], [], False, id="before-cut"),
    pytest.param([], [5], True, id="after-cut"),
    pytest.param([5], [], False, id="new-mark-after-cut"),
])
def test_joined_since(cuts_before, cuts_after, expected):
    memo = SpanMemo(20)
    for at in cuts_before:
        memo.cut(at)
    mark = memo.mark()
    for at in cuts_after:
        memo.cut(at)
    assert memo.joined_since(mark) is expected

# codechi:test zut
import pytest

from dan.testsel.graph import codegraph_complete


def answer(key="callers"):
    return {key: ["one"], "total": 1, "truncated": False,
            "definitions": [{key: ["one"], "total": 1, "truncated": False}]}


def modified(node, field, value):
    data = answer()
    target = data if node == "top" else data["definitions"][0]
    if field == "missing-total":
        del target["total"]
    else:
        target[field] = value
    return data


@pytest.mark.parametrize("data,key,expected", [
    pytest.param(answer("callers"), "callers", True, id="complete-callers"),
    pytest.param(answer("callees"), "callees", True, id="complete-callees"),
    pytest.param(answer("callers"), "callees", False, id="other-key"),
    pytest.param({"callers": [], "total": 0, "truncated": False, "definitions": []},
                 "callers", True, id="empty-definitions"),
    *[pytest.param(modified("top", "truncated", value), "callers", False, id=f"top-truncated-{value!r}")
      for value in (True, None, 0)],
    pytest.param(modified("definition", "truncated", True), "callers", False, id="definition-truncated-True"),
    *[pytest.param(modified("top", "total", value), "callers", False, id=f"top-total-{value!r}")
      for value in (2, "1", 1.0, True)],
    pytest.param(modified("definition", "total", 2), "callers", False, id="definition-total-2"),
    pytest.param(modified("top", "missing-total", None), "callers", False, id="top-missing-total"),
    pytest.param(modified("top", "callers", "one"), "callers", False, id="top-not-list"),
    pytest.param(None, "callers", False, id="non-dict-None"),
    pytest.param({**answer(), "definitions": [None]}, "callers", False, id="non-dict-definition"),
    pytest.param({key: value for key, value in answer().items() if key != "definitions"},
                 "callers", False, id="missing-definitions"),
    pytest.param({**answer(), "definitions": {}}, "callers", False, id="definitions-not-list"),
])
def test_codegraph_complete(data, key, expected):
    assert codegraph_complete(data, key) is expected

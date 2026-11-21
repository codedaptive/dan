import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_codegraph_complete import CODEGRAPH_LIMIT, codegraph_complete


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
    *[pytest.param(modified(node, "truncated", value), "callers", False, id=f"{node}-truncated-{value!r}")
      for node in ("top", "definition") for value in (True, None, "false", 0)],
    *[pytest.param(modified(node, "total", value), "callers", False, id=f"{node}-total-{value!r}")
      for node in ("top", "definition") for value in (2, "1", 1.0, True)],
    *[pytest.param(modified(node, "missing-total", None), "callers", False, id=f"{node}-missing-total")
      for node in ("top", "definition")],
    *[pytest.param(modified(node, "callers", "one"), "callers", False, id=f"{node}-not-list")
      for node in ("top", "definition")],
    *[pytest.param(value, "callers", False, id=f"non-dict-{value!r}") for value in (None, [], "text")],
    pytest.param({**answer(), "definitions": [None]}, "callers", False, id="non-dict-definition"),
    pytest.param({key: value for key, value in answer().items() if key != "definitions"},
                 "callers", False, id="missing-definitions"),
    pytest.param({**answer(), "definitions": {}}, "callers", False, id="definitions-not-list"),
])
def test_codegraph_complete(data, key, expected):
    assert codegraph_complete(data, key) is expected


def test_codegraph_limit():
    assert CODEGRAPH_LIMIT == 10000

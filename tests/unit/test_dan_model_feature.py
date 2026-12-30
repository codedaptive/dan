# codechi:test zut
import pytest

from dan.model.feature import Feature
from dan.model.feature_child import FeatureChild
from dan.model.pending_cleanup import PendingCleanup
from dan.model.policy_fault import PolicyFault


@pytest.mark.parametrize("answer,expected", [
    pytest.param(
        {"ok": True, "parent": "P", "children": [], "parent_ready": False},
        Feature(parent="P", children=(), parent_ready=False), id="empty"),
    pytest.param(
        {"ok": True, "parent": "P", "children": [
            {"id": "A", "group": "lib", "state": "withdrawn", "dependencies": [],
             "unmet_dependencies": [], "cleanup_pending": False},
            {"id": "B", "group": "app", "state": "cut", "dependencies": ["A"],
             "unmet_dependencies": ["A"], "cleanup_pending": True},
        ], "parent_ready": False},
        Feature(parent="P", children=(
            FeatureChild(id="A", group="lib", state="withdrawn", dependencies=(),
                         unmet_dependencies=(), cleanup_pending=False),
            FeatureChild(id="B", group="app", state="cut", dependencies=("A",),
                         unmet_dependencies=("A",), cleanup_pending=True),
        ), parent_ready=False), id="withdrawn-producer"),
    pytest.param(
        {"ok": True, "parent": "P", "children": [
            {"id": "A-01", "group": "lib", "state": "cut", "dependencies": [],
             "unmet_dependencies": [], "cleanup_pending": False, "attempt_of": "A"}], "parent_ready": False},
        "A", id="attempt-of"),
    pytest.param(
        {"ok": True, "parent": "P", "children": [
            {"id": "A", "group": "lib", "state": "cut", "dependencies": [],
             "unmet_dependencies": [], "cleanup_pending": False, "attempt_of": None}], "parent_ready": False},
        Feature(parent="P", children=(
            FeatureChild(id="A", group="lib", state="cut", dependencies=(),
                         unmet_dependencies=(), cleanup_pending=False, attempt_of=None),
        ), parent_ready=False), id="null-attempt-of"),
    pytest.param(
        {"ok": True, "parent": "P", "children": [
            {"id": "A", "group": "lib", "state": "cut", "dependencies": [],
             "unmet_dependencies": [], "cleanup_pending": False, "attempt_of": 42}], "parent_ready": False},
        None, id="non-string-attempt-of"),
    pytest.param({"ok": True, "parent": "P", "parent_ready": False}, None, id="missing-children"),
    pytest.param({"ok": True, "parent": "P", "children": [{}], "parent_ready": False}, None, id="incomplete-child"),
    pytest.param({"ok": True, "parent": "P", "children": []}, None, id="missing-readiness"),
])
def test_feature_from_answer(answer, expected):
    if expected is None:
        with pytest.raises(PolicyFault):
            Feature.from_answer(answer)
    elif isinstance(expected, str):
        assert Feature.from_answer(answer).children[0].attempt_of == expected
    else:
        result = Feature.from_answer(answer)
        assert result == expected
        assert all(child.attempt_of is None for child in result.children)


@pytest.mark.parametrize("links,child,expected", [
    pytest.param((("A", None), ("A-01", "A"), ("A-02", "A-01")), "A", "A-02", id="first"),
    pytest.param((("A", None), ("A-01", "A"), ("A-02", "A-01")), "A-01", "A-02", id="middle"),
    pytest.param((("A", None), ("A-01", "A"), ("A-02", "A-01")), "A-02", "A-02", id="last"),
    pytest.param((("A", None),), "unknown", None, id="unknown"),
    pytest.param((("A", "A-01"), ("A-01", "A")), "A", None, id="cycle"),
    pytest.param((("A", None), ("A-01", "A"), ("A-02", "A")), "A", None, id="fork"),
])
def test_current_attempt(links, child, expected):
    children = tuple(FeatureChild(name, "lib", "closed", (), (), False, attempt_of=previous)
                     for name, previous in links)
    feature = Feature("P", children, False)
    if expected is None:
        with pytest.raises(PolicyFault) as error:
            feature.current_attempt(child)
        if child != "unknown":
            assert error.value.outcome == "unreadable-json"
    else:
        assert feature.current_attempt(child) == expected


@pytest.mark.parametrize("answer,expected", [
    pytest.param(
        {"ok": True, "pending": [{"id": "A", "group": "lib", "error": "busy"},
                                 {"id": "B", "group": "app", "error": "denied"}]},
        (PendingCleanup(id="A", group="lib", error="busy"),
         PendingCleanup(id="B", group="app", error="denied")), id="nonempty"),
    pytest.param({"ok": True}, None, id="missing-pending"),
    pytest.param({"ok": True, "pending": {}}, None, id="pending-not-list"),
    pytest.param({"ok": True, "pending": [{"id": "A", "group": "lib"}]}, None, id="missing-error"),
    pytest.param({"ok": True, "pending": [{"id": "A", "group": "lib", "error": None}]}, None, id="null-error"),
])
def test_pending_cleanup_from_answer(answer, expected):
    if expected is None:
        with pytest.raises(PolicyFault) as error:
            PendingCleanup.from_answer(answer)
        assert error.value.outcome == "unreadable-json"
    else:
        assert PendingCleanup.from_answer(answer) == expected

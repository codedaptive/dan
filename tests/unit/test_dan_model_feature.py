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
    pytest.param({"ok": True, "parent": "P", "parent_ready": False}, None, id="missing-children"),
    pytest.param({"ok": True, "parent": "P", "children": [{}], "parent_ready": False}, None, id="incomplete-child"),
    pytest.param({"ok": True, "parent": "P", "children": []}, None, id="missing-readiness"),
])
def test_feature_from_answer(answer, expected):
    if expected is None:
        with pytest.raises(PolicyFault):
            Feature.from_answer(answer)
    else:
        assert Feature.from_answer(answer) == expected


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

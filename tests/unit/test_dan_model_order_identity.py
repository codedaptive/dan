from dataclasses import FrozenInstanceError, replace

import pytest


@pytest.mark.parametrize("group_field", [
    pytest.param({}, id="group-absent"),
    pytest.param({"group": None}, id="group-null"),
])
def test_from_answer(group_field):
    from dan.model.order_identity import OrderIdentity

    record = {"id": "parent", "goal": "ship", "done_when": "done", **group_field}
    assert OrderIdentity.from_answer(record) == OrderIdentity(
        order="parent", group=None, parent=None, goal="ship", done_when="done", attempt_of=None, dependencies=())


@pytest.mark.parametrize("changes,expected", [
    pytest.param({}, (), id="same"),
    pytest.param({"order": "other"}, ("order",), id="order"),
    pytest.param({"group": "other"}, ("group",), id="group"),
    pytest.param({"parent": "other"}, ("parent",), id="parent"),
    pytest.param({"goal": "other"}, ("goal",), id="goal"),
    pytest.param({"done_when": "other"}, ("done_when",), id="done-when"),
    pytest.param({"attempt_of": "earlier"}, ("attempt_of",), id="attempt-of"),
    pytest.param({"dependencies": ("other",)}, ("dependencies",), id="dependencies"),
    pytest.param({"group": "other", "goal": "other"}, ("group", "goal"), id="multiple"),
])
def test_differences(changes, expected):
    from dan.model.order_identity import OrderIdentity

    original = OrderIdentity(order="child", group="lib", parent="feature", goal="ship", done_when="done",
                             attempt_of=None, dependencies=("producer",))
    assert original.differences(replace(original, **changes)) == expected


def test_order_identity_is_frozen():
    from dan.model.order_identity import OrderIdentity

    identity = OrderIdentity(order="child", group="lib", parent=None, goal="ship", done_when="done",
                             attempt_of=None, dependencies=())
    with pytest.raises(FrozenInstanceError):
        identity.goal = "changed"

from dataclasses import FrozenInstanceError, replace

import pytest


@pytest.mark.parametrize("fields,refusal", [
    pytest.param({}, None, id="group-absent"),
    pytest.param({"group": None}, None, id="group-null"),
    pytest.param({"group": ""}, None, id="group-empty"),
    pytest.param({"parent": "feature"}, "unreadable-json", id="child-group-absent"),
    pytest.param({"parent": "feature", "group": None}, "unreadable-json", id="child-group-null"),
    pytest.param({"parent": "feature", "group": ""}, "unreadable-json", id="child-group-empty"),
])
def test_from_answer(fields, refusal):
    from dan.model.order_identity import OrderIdentity
    from dan.model.policy_fault import PolicyFault

    record = {"id": "parent", "goal": "ship", "done_when": "done", **fields}
    if refusal:
        with pytest.raises(PolicyFault) as error:
            OrderIdentity.from_answer(record)
        assert error.value.outcome == refusal
        return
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

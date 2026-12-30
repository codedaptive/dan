import importlib.util
import json
import sys
from dataclasses import dataclass, fields
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from dan.landing.features.cut_parent import cut_parent
from dan.model.policy_fault import PolicyFault


@pytest.mark.parametrize(
    "case,changes,goal,done,policy_goal,policy_done",
    [
        pytest.param("new", {}, "goal", "done", "goal", "done", id="new-parent"),
        pytest.param("replay", {}, "goal", "done", "goal", "done", id="replay-missing-local"),
        pytest.param("existing", {}, "goal", "done", "goal", "done", id="replay-existing-local"),
        pytest.param("staff", {}, None, "", "staff work order feature", "not given", id="staff-replay"),
        pytest.param("mismatch", {"order": "other"}, "goal", "done", "goal", "done", id="order-mismatch"),
        pytest.param("mismatch", {"group": "app"}, "goal", "done", "goal", "done", id="group-mismatch"),
        pytest.param("mismatch", {"parent": "other"}, "goal", "done", "goal", "done", id="parent-mismatch"),
        pytest.param("mismatch", {"goal": "other"}, "goal", "done", "goal", "done", id="goal-mismatch"),
        pytest.param("mismatch", {"done_when": "other"}, "goal", "done", "goal", "done", id="done-when-mismatch"),
        pytest.param("mismatch", {"attempt_of": "other"}, "goal", "done", "goal", "done", id="attempt-of-mismatch"),
        pytest.param("mismatch", {"dependencies": ("other",)}, "goal", "done", "goal", "done", id="dependencies-mismatch"),
        pytest.param("mismatch", {"group": "app", "goal": "other"}, "goal", "done", "goal", "done",
                     id="group-and-goal-mismatch"),
    ],
)
def test_cut_parent(landing_case, monkeypatch, capsys, case, changes, goal, done, policy_goal, policy_done):
    if importlib.util.find_spec("dan.model.order_identity") is None:
        @dataclass(frozen=True)
        class OrderIdentity:
            order: str
            group: str | None
            parent: str | None
            goal: str
            done_when: str
            attempt_of: str | None
            dependencies: tuple[str, ...]

            def differences(self, other):
                return tuple(field.name for field in fields(self)
                             if getattr(self, field.name) != getattr(other, field.name))

        module = ModuleType("dan.model.order_identity")
        module.OrderIdentity = OrderIdentity
        monkeypatch.setitem(sys.modules, module.__name__, module)
    else:
        from dan.model.order_identity import OrderIdentity

    ports, team = landing_case
    ports.promotion_store = Path("/authoritative/store")
    identity_fields = {"order": "feature", "group": None, "parent": None, "goal": policy_goal,
                       "done_when": policy_done, "attempt_of": None, "dependencies": ()}
    identity = OrderIdentity(**(identity_fields | changes))
    cuts, reads = [], []

    def cut(order, **kwargs):
        cuts.append((order, kwargs))
        if case != "new":
            raise PolicyFault("record-exists")
        return {}

    def order(name, *, store):
        reads.append((name, store))
        return identity

    ports.feature_policy = SimpleNamespace(cut=cut, order=order)
    path = team.dir / "v55-features.json"
    if case in ("existing", "staff"):
        cut_parent(ports, team, "feature", goal, done)
        assert reads == [("feature", ports.promotion_store)]
        original = json.loads(ports.files.read_text(path))
        original["feature"]["children"] = [{"id": "child", "parent": "feature", "group": "app", "state": "cut",
                                             "dependencies": [], "unmet_dependencies": []}]
        team.save_record(path, original)
        before = ports.files.read_bytes(path)

    if case == "mismatch":
        with pytest.raises(SystemExit) as refusal:
            cut_parent(ports, team, "feature", goal, done)
        message = capsys.readouterr().err
        assert refusal.value.code == 3
        assert refusal.value.rule == "record-exists"
        assert "record-exists" in message
        assert "parent feature" in message
        assert set(changes) == set(message.partition("differs in")[2].replace(",", " ").split())
        assert not ports.files.exists(path)
    else:
        cut_parent(ports, team, "feature", goal, done)
        feature = json.loads(ports.files.read_text(path))["feature"]
        assert feature["parent"] == "feature"
        assert feature["dan"] == {"goal": goal, "done": done}
        if case in ("existing", "staff"):
            assert ports.files.read_bytes(path) == before
        else:
            assert feature["children"] == []

    count = 2 if case in ("existing", "staff") else 1
    assert len(cuts) == count
    for name, args in cuts:
        assert name == "feature"
        assert args["store"] == ports.promotion_store
        assert args["group"] is None
        assert "parent" not in args
        assert (args["goal"], args["done_when"]) == (policy_goal, policy_done)
    assert reads == ([] if case == "new" else [("feature", ports.promotion_store)] * count)

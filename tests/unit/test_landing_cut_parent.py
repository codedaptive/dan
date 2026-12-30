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
    "case,group,goal",
    [
        pytest.param("new", None, "goal", id="new-parent"),
        pytest.param("replay", None, "goal", id="replay-missing-local"),
        pytest.param("existing", None, "goal", id="replay-existing-local"),
        pytest.param("mismatch", "app", "other goal", id="group-and-goal-mismatch"),
    ],
)
def test_cut_parent(landing_case, monkeypatch, capsys, case, group, goal):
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
    identity = OrderIdentity("feature", group, None, goal, "done", None, ())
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
    if case == "existing":
        cut_parent(ports, team, "feature", "goal", "done")
        assert reads == [("feature", ports.promotion_store)]
        original = json.loads(ports.files.read_text(path))
        original["feature"]["children"] = [{"id": "child", "parent": "feature", "group": "app", "state": "cut",
                                             "dependencies": [], "unmet_dependencies": []}]
        team.save_record(path, original)
        before = ports.files.read_bytes(path)

    if case == "mismatch":
        with pytest.raises((SystemExit, ValueError)) as refusal:
            cut_parent(ports, team, "feature", "goal", "done")
        message = str(refusal.value) + capsys.readouterr().err
        assert all(word in message for word in ("feature", "group", "goal"))
        assert not ports.files.exists(path)
    else:
        cut_parent(ports, team, "feature", "goal", "done")
        feature = json.loads(ports.files.read_text(path))["feature"]
        assert feature["parent"] == "feature"
        assert feature["dan"] == {"goal": "goal", "done": "done"}
        if case == "existing":
            assert ports.files.read_bytes(path) == before
        else:
            assert feature["children"] == []

    count = 2 if case == "existing" else 1
    assert len(cuts) == count
    for name, args in cuts:
        assert name == "feature"
        assert args["store"] == ports.promotion_store
        assert args["group"] is None
        assert "parent" not in args
        assert (args["goal"], args["done_when"]) == ("goal", "done")
    assert reads == ([] if case == "new" else [("feature", ports.promotion_store)] * count)

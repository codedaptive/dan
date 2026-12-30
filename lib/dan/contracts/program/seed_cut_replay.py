import json

import pytest


def seed_cut_replay(binary, policy, case, store, _command, _require, seed_feature):
    _require(binary, "show")
    _require(binary, "cut")
    if "pinned" in case:
        order = "replay-probe"
        policy.cut(order, store=store, group=None, goal="fixture", done_when="done",
                   at="2026-12-26T09:00:00Z", actor="dan")
    else:
        order = "parent-replay-probe"
        seed_feature(policy, ("replay-probe", [], [], False), store, requires_feature=False)
    probe = _command(binary, "show", order, "--store", str(store), "--json")
    assert probe.returncode == 0, (probe.stdout, probe.stderr)
    shown = json.loads(probe.stdout)
    assert shown.get("ok") is True and isinstance(shown.get("record"), dict)
    if not {"id", "goal", "done_when"} <= shown["record"].keys():
        pytest.skip("ccwko show lacks order identity fields")
    policy.order(order, store=store)
    if case["name"] == "replay-child":
        seed_feature(policy, ("replay-child", [("cut", "producer", ())], [], False), store,
                     requires_feature=False)

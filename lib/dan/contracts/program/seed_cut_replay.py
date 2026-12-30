from functools import partial
import json
from pathlib import Path

import pytest


def _assert_pinned_cut_wire(proc, pinned, cut_record, refusal):
    revision = Path(proc.argv[0]).with_name("revision")
    if not (revision.is_file() and revision.read_text().startswith(pinned["revision"])):
        pytest.skip(f"raw wire check needs ccwko {pinned['revision']}")
    for raw in (cut_record, json.loads(proc.result.stdout)["record"]):
        assert {name: raw[name] for name in pinned["record"]} == pinned["record"]
    assert (refusal.returncode, json.loads(refusal.stdout)["rule"]) == (pinned["exit"], pinned["rule"])


def seed_cut_replay(binary, policy, case, store, _command, _require, seed_feature):
    _require(binary, "show")
    _require(binary, "cut")
    if case["name"].startswith("groupless"):
        return partial(_assert_pinned_cut_wire, policy.proc) if case.get("repeat") else None
    seed_feature(policy, ("replay-probe", [], [], False), store, requires_feature=False)
    probe = _command(binary, "show", "parent-replay-probe", "--store", str(store), "--json")
    assert probe.returncode == 0, (probe.stdout, probe.stderr)
    shown = json.loads(probe.stdout)
    assert shown.get("ok") is True and isinstance(shown.get("record"), dict)
    if not {"id", "goal", "done_when"} <= shown["record"].keys():
        pytest.skip("ccwko show lacks order identity fields")
    if case["name"] == "replay-child":
        seed_feature(policy, ("replay-child", [("cut", "producer", ())], [], False), store,
                     requires_feature=False)

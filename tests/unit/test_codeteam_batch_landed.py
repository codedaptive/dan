import contextlib
import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from codeteam_batch_landed import batch_landed

ENTRY = {"review": "land", "tips": [["a", "ta"]]}


def fake_land(land_entry=None):
    return SimpleNamespace(Lock=lambda team_: contextlib.nullcontext(), entry_members=lambda e: e["tips"],
                           land_entry=Mock(side_effect=land_entry), CONFLICT=2)


def queued(tmp_path, name, entry=ENTRY):
    path = tmp_path / name
    path.write_text(json.dumps(entry))
    return path


@pytest.mark.parametrize("previous,batch,expected", [(960.0, 300, 960.0), (400.0, 1000, 1000.0), (None, 120, 120.0)])
def test_batch_rows_and_maximum_stage2_measure_saved_for_every_member_before_landing(tmp_path, previous, batch,
                                                                                      expected):
    entry = {"review": "land", "tips": [["a", "ta"], ["b", "tb"]]}
    path = queued(tmp_path, "entry.json", entry)
    records = {wo: {"wo": wo, "stage2": [{"step": "old"}], **({"stage2_tests_s": previous} if previous else {})}
               for wo in ("a", "b")}
    saved = []
    team = SimpleNamespace(wo=lambda wo: records[wo], save_wo=lambda rec: saved.append(json.loads(json.dumps(rec))))

    def land_entry(team_, path_):
        assert [(rec["wo"], rec["stage2"], rec.get("stage2_tests_s")) for rec in saved] == [
            (wo, [{"step": "old"}, {"step": "batch", "kept": "batch-123"}], expected) for wo in ("a", "b")]
        return 0

    land = fake_land(land_entry)
    rows = [{"step": "batch", "kept": "batch-123"}]
    assert batch_landed(team, land, [(path, entry)], {"rows": rows, "tests_s": batch}) is True
    land.land_entry.assert_called_once_with(team, path)


def test_held_entry_is_not_landed(tmp_path):
    entry = {**ENTRY, "hold": True}
    land = fake_land()
    team = SimpleNamespace(wo=lambda wo: {"wo": wo}, save_wo=Mock())
    assert batch_landed(team, land, [(queued(tmp_path, "entry.json", entry), entry)], {"rows": []}) is True
    land.land_entry.assert_not_called()


@pytest.mark.parametrize("after_refusal, expected, landed", [
    ("held", True, ["first", "later"]),
    ("retained", False, ["first"]),
    ("removed", False, ["first"]),
], ids=["moved-entry-skipped-later-lands", "refusal-stops-retained-entry", "refusal-stops-removed-entry"])
def test_refused_entry(tmp_path, after_refusal, expected, landed):
    first, later = queued(tmp_path, "first.json"), queued(tmp_path, "later.json")

    def land_entry(team_, path_):
        if path_ != first:
            return 0
        if after_refusal == "held":
            first.write_text(json.dumps({**ENTRY, "hold": True}))
        elif after_refusal == "removed":
            first.unlink()
        return 5

    land = fake_land(land_entry)
    team = SimpleNamespace(wo=lambda wo: {"wo": wo}, save_wo=Mock())
    assert batch_landed(team, land, [(first, ENTRY), (later, ENTRY)], {"rows": []}) is expected
    assert land.land_entry.call_args_list == [call(team, tmp_path / f"{name}.json") for name in landed]

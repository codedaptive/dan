# codechi:test zit
import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from dan.integration.batch_landed import batch_landed

ENTRY = {"review": "land", "tips": [["a", "ta"]]}


@pytest.mark.parametrize("previous,batch,expected", [(960.0, 300, 960.0), (400.0, 1000, 1000.0), (None, 120, 120.0)])
def test_batch_rows_and_maximum_stage2_measure_saved_for_every_member_before_landing(fake_land, queued_entry, previous,
                                                                                      batch, expected):
    entry = {"review": "land", "tips": [["a", "ta"], ["b", "tb"]]}
    path = queued_entry("entry.json", entry)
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


def test_held_entry_is_not_landed(fake_land, queued_entry):
    entry = {**ENTRY, "hold": True}
    land = fake_land()
    team = SimpleNamespace(wo=lambda wo: {"wo": wo}, save_wo=Mock())
    assert batch_landed(team, land, [(queued_entry("entry.json", entry), entry)], {"rows": []}) is True
    land.land_entry.assert_not_called()


@pytest.mark.parametrize("after_refusal, expected, landed", [
    ("held", True, ["first", "later"]),
    ("retained", False, ["first"]),
    ("removed", False, ["first"]),
], ids=["moved-entry-skipped-later-lands", "refusal-stops-retained-entry", "refusal-stops-removed-entry"])
def test_refused_entry(fake_land, queued_entry, tmp_path, after_refusal, expected, landed):
    first, later = queued_entry("first.json", ENTRY), queued_entry("later.json", ENTRY)

    def land_entry(team_, path_):
        if path_ != first:
            return 0
        if after_refusal == "held":
            land.files.write_text(first, json.dumps({**ENTRY, "hold": True}))
        elif after_refusal == "removed":
            land.files.remove(first)
        return 5

    land = fake_land(land_entry)
    team = SimpleNamespace(wo=lambda wo: {"wo": wo}, save_wo=Mock())
    assert batch_landed(team, land, [(first, ENTRY), (later, ENTRY)], {"rows": []}) is expected
    assert land.land_entry.call_args_list == [call(team, tmp_path / f"{name}.json") for name in landed]

# codechi:test zit
import contextlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.batch_send_back import batch_send_back


@pytest.mark.parametrize(
    ("results", "frames", "reason"),
    [
        (
            [{"name": "test", "outcome": "FAIL"}],
            [["src/a.py", 4]],
            "integration step failed at 1234567890: test; its diff holds src/a.py:4",
        ),
        (
            [{"name": "unit", "outcome": "PASS"}, {"name": "zit", "outcome": "FAIL"},
             {"name": "rit", "outcome": "TIMEOUT"}],
            [["src/a.py", None], ["src/b.py", 9]],
            "integration step failed at 1234567890: zit, rit; its diff holds src/a.py, src/b.py:9",
        ),
        (
            [{"name": "test", "outcome": "FAIL"}],
            [],
            "integration step failed at 1234567890: test",
        ),
        (
            [{"name": "skip", "outcome": "SKIPPED"}, {"name": "zit", "outcome": "FAIL"}],
            [],
            "integration step failed at 1234567890: zit",
        ),
    ],
    ids=["one-failure-and-frame", "multiple-failures-and-frames", "no-frames", "skipped-not-named"],
)
def test_send_back_removes_queue_records_saved_rows_and_notifies_first_zone(shared_files, tmp_path, results, frames, reason):
    path = tmp_path / "entry.json"
    entry = {"tips": [["a", "ta"], ["b", "tb"]]}
    shared_files.write_text(path, json.dumps(entry))
    records = {"a": {"wo": "a", "zone": "alpha", "queued": "now", "stage2": []},
               "b": {"wo": "b", "zone": "beta", "queued": "now", "stage2": [{"step": "old"}]}}
    team = SimpleNamespace(integration="integration", wo=lambda wo: records[wo], save_wo=Mock(),
                           notify=Mock(), log=Mock())
    land = SimpleNamespace(files=shared_files, Lock=lambda team_: contextlib.nullcontext(), entry_members=lambda e: e["tips"],
                           zone_session=lambda team_, zone: "Coord-" + zone, now=lambda: "time",
                           integration_send_back=Mock(return_value="request"))
    run = {"commit": "1234567890abcdef", "rows": [{"step": "failed", "kept": "batch"}],
           "results": results}
    assert batch_send_back(team, land, (path, entry), run, frames) is None
    assert not shared_files.exists(path)
    assert all("queued" not in record for record in records.values())
    assert records["a"]["stage2"] == [{"step": "failed", "kept": "batch"}]
    assert records["b"]["stage2"] == [{"step": "old"}, {"step": "failed", "kept": "batch"}]
    land.integration_send_back.assert_called_once_with(["a", "b"], "integration", "1234567890abcdef",
                                                       run["results"], frames)
    team.notify.assert_called_once_with("Coord-alpha", "REQUEST", "request")
    team.log.assert_called_once_with({"time": "time", "wos": ["a", "b"], "result": "integration failed",
                                      "reason": reason})

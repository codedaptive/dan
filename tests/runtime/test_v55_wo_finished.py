# codechi:test zit
import json

import pytest

from branch_cases import branch_team


@pytest.mark.parametrize("extra,expected", [
    pytest.param({"removed_by": "abandoned"}, False, id="abandoned-unjoined"),
    pytest.param({"removed_by": "folder-remove"}, False, id="folder-remove-unjoined"),
    pytest.param({"removed_by": "folder-remove", "joined": "2026-01-01T00:00:00-06:00"}, True,
                 id="folder-remove-joined"),
    pytest.param({"removed_by": "abandoned", "joined": "2026-01-01T00:00:00-06:00"}, True,
                 id="abandoned-joined"),
    pytest.param({"removed_by": "join", "joined": "2026-01-01T00:00:00-06:00"}, True, id="join-joined"),
    pytest.param({}, True, id="plain-retired"),
])
def test_v55_wo_finished(runtime_session, tmp_path, extra, expected):
    t = branch_team({"land": {"enabled": True}}, tmp_path)
    t.root = tmp_path
    wo_dir = tmp_path / "land" / "wo"
    runtime_session.ports.files.ensure_folder(wo_dir)
    record = {"wo": "item", "zone": "z", "tree": "/fixture/item", "branch": "wo/z/item", "tip": "a",
              "retired": "2026-01-01T00:00:00-06:00", **extra}
    runtime_session.ports.files.write_text(wo_dir / "item.retired.json", json.dumps(record))

    assert runtime_session.v55_wo_finished(t)("wo/z/item") is expected

"""G8 rechecks a member against the zone's standing approval."""
import importlib
import json
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_unapproved_rework", run=None)


@pytest.mark.parametrize("records, expected", [
    pytest.param([{"commit_id": "B", "zone": "app"}],
                 [{"change_id": "X", "zone": "app", "commit": "A"}], id="reworked"),
    pytest.param([{"commit_id": "A", "zone": "app"}], [], id="same-commit"),
    pytest.param([], [], id="no-approval"),
    pytest.param([{"commit_id": "A", "zone": "app", "published": True},
                  {"commit_id": "B", "zone": "app"}], [], id="published-member-next-squash"),
    pytest.param([{"commit_id": "B", "zone": "other"}], [], id="other-zone"),
])
def test_unapproved_members(tmp_path, records, expected):
    team = SimpleNamespace(dir=tmp_path)
    approvals = tmp_path / "approvals"
    approvals.mkdir()
    for record in records:
        data = {"approved": "2026-12-01T00:00:00+00:00", "how": "review", "previous": None, **record}
        (approvals / f"{record['commit_id']}.json").write_text(json.dumps(data))
    member = {"change_id": "X", "zone": "app", "commit": "A"}
    assert cl.unapproved_members(team, member) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

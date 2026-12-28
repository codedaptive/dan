# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.approval.review_waits import review_waits
from dan.model.process import Result
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize("refs,approvals,seat,expected", [
    pytest.param([("refs/wuji/squash/app", "C1", " change-1 \n")], [], "Warden",
                 [{"zone": "app", "change_id": "change-1", "reviewer": "Warden", "made_at": 1700000001}], id="waiting"),
    pytest.param([("refs/wuji/squash/app", "C1", "change-1")], [("app", "C1")], "Warden", [], id="approved"),
    pytest.param([("refs/wuji/squash/app", "C1", "change-1")], [("app", "C1", {"published": True})],
                 "Warden", [], id="published-at-commit"),
    pytest.param([("refs/wuji/squash/app", "C2", "change-2")], [("app", "C1")], "Warden",
                 [{"zone": "app", "change_id": "change-2", "reviewer": "Warden", "made_at": 1700000002}], id="reworked"),
    pytest.param([], [], "Warden", [], id="no-squashes"),
    pytest.param([("refs/wuji/request-squash/app/work", "C1", "request")], [], "Warden", [], id="request-squash-ignored"),
    pytest.param([("refs/wuji/squash/app", "C1", "change-1")], [], "Sentinel",
                 [{"zone": "app", "change_id": "change-1", "reviewer": "Sentinel", "made_at": 1700000001}], id="configured-guard-seat"),
    pytest.param([("refs/wuji/squash/web", "C3", ""), ("refs/wuji/squash/app", "C1", " a ")], [], "Warden",
                 [{"zone": "app", "change_id": "a", "reviewer": "Warden", "made_at": 1700000001},
                  {"zone": "web", "change_id": "", "reviewer": "Warden", "made_at": 1700000003}], id="zone-order-and-empty-change"),
])
def test_review_waits(ports, monkeypatch, refs, approvals, seat, expected):
    team = SimpleNamespace(repo=Path("/repo"), dir=Path("/team"), m={"guard": "Warden"},
                           c=lambda key, default: seat if key == "kong" and seat == "Sentinel" else default)
    ports.git_history.squash_refs = lambda repo: refs
    times = {"C1": b"C1 1700000001\n", "C2": b"C2 1700000002\n", "C3": b"C3 1700000003\n"}
    ports.proc.programs["git"] = lambda call: (0, Result(0, b"".join(times[c] for c in call.argv[4:])))
    ports.files.ensure_folder(team.dir / "approvals")
    for zone, commit, *extra in approvals:
        ports.files.write_text(team.dir / "approvals" / f"{commit}.json", json.dumps(
            {"commit_id": commit, "zone": zone, "approved": "2026-12-01T00:00:00+00:00", **(extra[0] if extra else {})}))
    for name in ("write", "write_text", "write_atomic", "append", "remove", "remove_tree", "move_atomic", "ensure_folder"):
        monkeypatch.setattr(ports.files, name, Mock(side_effect=AssertionError("review_waits must not write")))
    assert review_waits(ports, team) == expected

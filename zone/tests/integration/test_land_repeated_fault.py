from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.landing.folders.zone_push_fault import zone_push_fault
from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.shared.refuse_v54 import refuse_v54
from dan.landing.shared.v54_refused import V54Refused
from dan.paths.fault_log import fault_log_path
from dan.program.landing import landing_ports


@pytest.mark.parametrize("writer,intervals,reason,owner,line_count", [
    pytest.param("refusal", (0, 600), "ccjin check failed", "Jin", 2, id="refusal-repeated"),
    pytest.param("refusal", (0,), "ccjin check failed", None, 1, id="refusal-once"),
    pytest.param("zone-push", (0, 600), "zone push failed", "Dan", 2, id="zone-push-repeated"),
    pytest.param("v54", (0, 30), "v54-refused", None, 1, id="v54-deduped"),
    pytest.param("refusal", (0, 3601), "ccjin check failed", None, 2, id="refusal-after-hour"),
])
def test_land_repeated_fault(tmp_path, writer, intervals, reason, owner, line_count):
    ports = landing_ports(Path(__file__).resolve().parents[3] / "bin")
    ports.home = tmp_path / "home"
    ports.clock = FakeClock(1_700_000_000)
    notices = []
    manifest = {"seats": {"orchestrator": "Orc-Dan"}, "land": {"enabled": True, "v55": False}}
    team = SimpleNamespace(
        m=manifest,
        manifest=tmp_path / "team.toml",
        repo=tmp_path / "repo",
        notify=lambda to, kind, text: notices.append((to, kind, text)),
    )

    for interval in intervals:
        ports.clock.sleep(interval)
        if writer == "refusal":
            refusal_fault(ports, team, tmp_path / "folder", reason, 0)
        elif writer == "zone-push":
            zone_push_fault(ports, team, "coord-land", reason)
        else:
            with pytest.raises(V54Refused):
                refuse_v54(ports, team, manifest)

    assert len(fault_log_path(ports.home).read_text().splitlines()) == line_count
    if owner is None:
        assert notices == []
    else:
        assert len(notices) == 1
        to, kind, text = notices[0]
        assert (to, kind) == ("Orc-Dan", "NOTE")
        assert owner in text
        assert reason in text

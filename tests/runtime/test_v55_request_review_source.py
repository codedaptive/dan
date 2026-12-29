from pathlib import Path
from types import MethodType, SimpleNamespace

import pytest

from dan.runtime.approvals import Approvals
from dan.runtime.roles_landing import land_cmd


@pytest.mark.parametrize("approval,review", [
    pytest.param("scripted", "send-back", id="scripted"),
    pytest.param("kong", "fix-forward", id="kong-fix-forward"),
    pytest.param("kong", "send-back", id="kong-send-back"),
])
def test_land_role_values_request_findings(approval, review):
    approvals = Approvals(SimpleNamespace())
    approvals.TOOL_DIR = Path("tools")
    approvals.land_cmd = MethodType(land_cmd, approvals)
    team = SimpleNamespace(
        m={"land": {"approval": approval}, "review": review},
        manifest="team.toml",
        guard="Kong",
        orc_name=lambda: "Orc",
        cmd=lambda verb: f"codeteam {verb}",
    )
    text = approvals.land_role_values(team)["zone_kong_review"]
    assert "FIX-FORWARD:" not in text

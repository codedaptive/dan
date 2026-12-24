# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

import pytest

from seat_role_team import seat_role_team


@pytest.mark.parametrize("case", ["zone-role", "lane-folders"], ids=["zone-role", "lane-folders"])
def test_notes_in_ledger_render(runtime_session, seat_role_team, tmp_path, case):
    if case == "zone-role":
        ledger = "/led/runtime"
        seat_role_team.mirror_remote = "none"
        values = runtime_session.common_values(seat_role_team)
        values.update(dict.fromkeys(("lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel",
                                     "name", "channel"), "fixture"))
        values["ledger"] = ledger
        template = Path(__file__).resolve().parents[3] / "roles" / "zone-v55.md"
        text = runtime_session.render(template.read_text(), values)
    else:
        ledger = tmp_path / "led" / "runtime"
        team = SimpleNamespace(
            ledger=lambda name: tmp_path / "led" / name, scratchpad=lambda name: tmp_path / "scratch" / name,
            tier_of=lambda name: None, assistants={}, root=tmp_path, base="main", integration="integration",
            m={"land": {"enabled": True, "v55": True}}, lab=False, session_links={},
        )
        text = runtime_session.folders_section(team, {"lanes": {"runtime": {}}}, "runtime")
    assert f"{ledger}/notes/<wo>/" in text
    assert text.count("/notes/") == text.count(f"{ledger}/notes/")
    if case == "zone-role":
        assert "/wo/" not in text
    else:
        wo_row = next(line for line in text.splitlines() if f"{tmp_path}/wo/runtime`" in line)
        assert f"{ledger}/notes/<wo>/" in wo_row
        assert "`make clean`" in wo_row
        assert "join" in wo_row
        assert "tingclean" not in wo_row
        assert "zit" not in wo_row

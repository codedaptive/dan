# codechi:test zit
import re
from pathlib import Path

import pytest

from seat_role_team import seat_role_team


TEMPLATES = [
    "orchestrator.md",
    "zone.md",
    "zone-v55.md",
    "lane-owner.md",
    "verifier.md",
    "docs.md",
    "assistant.md",
    "assistants/backporter.md",
    "assistants/designer.md",
    "assistants/director.md",
    "assistants/kong.md",
    "assistants/kong-v55.md",
    "assistants/kong-v55-scripted.md",
    "assistants/nagatha.md",
    "assistants/nagatha-v55.md",
    "assistants/perkins.md",
    "assistants/perkins-land.md",
]


@pytest.fixture(params=[0, 2], ids=["jin-0", "jin-2"])
def jin(request):
    return request.param


@pytest.fixture(params=["send-back", "fix-forward", "scripted"])
def review_mode(request):
    return request.param


@pytest.fixture
def rendered_role(runtime_session, seat_role_team, template, jin, review_mode):
    seat_role_team.mirror_remote = "none"
    seat_role_team.m["land"]["jin"] = jin
    if review_mode == "fix-forward":
        seat_role_team.m["review"] = review_mode
    elif review_mode == "scripted":
        seat_role_team.m["land"]["approval"] = review_mode
    source = (Path(__file__).resolve().parents[3] / "roles" / template).read_text()
    values = runtime_session.common_values(seat_role_team)
    values.update(runtime_session.ccjin_values(seat_role_team, {"path": "lib/app"}, values["ccjin"]))
    seat_keys = (
        "name", "job", "cwd", "channel", "assistant_link_rows", "branch", "lane_rows", "assistant_rows",
        "link_rows", "promotion", "start_lanes", "lane", "lane_path", "coord", "walls", "guide", "ledger",
        "lane_channel", "worktree", "workdir_note", "coder", "lane_branch", "unit_wt", "branch_rows", "sleep_cmd",
    )
    values.update({name: "fixture" for name in seat_keys if name not in values})
    return runtime_session.render(source, values)


@pytest.mark.parametrize("template", TEMPLATES)
def test_rendered_role_names_actions(rendered_role):
    assert "{{" not in rendered_role
    markers = ("--- G7 step", "--- end of G7 step", "g7-run:", "placeless G7 failure")
    text = re.sub(
        r"`[^`]*`",
        lambda match: "" if any(marker in match.group() for marker in markers) else match.group(),
        rendered_role,
    )
    assert not re.search(r"\bG[1-9]\b|\bStage [0-9]", text)


@pytest.mark.parametrize("template", TEMPLATES)
def test_rendered_role_has_standing_line(rendered_role):
    assert (
        "name the action, not a gate or stage number; each update says the change, "
        "what ran, the result, what is blocked and who acts next"
    ) in rendered_role.casefold()


@pytest.mark.parametrize("template", ["zone-v55.md"])
def test_zone_role_tool_check_before_join(rendered_role, runtime_session, seat_role_team):
    land = runtime_session.land_cmd(seat_role_team)
    before = [line for line in rendered_role.splitlines() if line.startswith("- Before the join, run `")]
    assert len(before) == 1
    assert f"`{land} tool-check --wo <wo>`" in before[0]
    assert "on the final request tree" in before[0]
    assert "(rebase, resolve or edit)" in before[0]
    join = [line for line in rendered_role.splitlines() if line.startswith("- Join the zone:")]
    assert len(join) == 1
    for token in ("partner", "Exit 3:", "refused", "nothing moved"):
        assert token in join[0]
    assert "Exit 2" in join[0]
    exit_3, exit_2 = join[0].split("Exit 2", 1)
    assert f"`{land} tool-check --wo <wo>` again, then join again" in exit_3
    assert f"`{land} tool-check --wo <wo>`" in exit_2


@pytest.mark.parametrize("template", ["zone-v55.md"])
def test_zone_role_codex_task_name(rendered_role):
    lines = [line for line in rendered_role.splitlines() if "task_name = <kind>__<unit slug>[__<n>]" in line]
    assert len(lines) == 1
    for token in ("`counted`", "`join`", "`resume`", "lowercased", "one `_`", "a repeat needs a fresh name"):
        assert token in lines[0]

# codechi:test zit
from pathlib import Path

import pytest

from seat_role_team import seat_role_team


@pytest.mark.parametrize("switched", [
    pytest.param(False, id="unswitched"),
    pytest.param(True, id="switched"),
])
@pytest.mark.parametrize("jin", [0, 2], ids=["jin-0", "jin-2"])
def test_zone_role_follows_jin(runtime_session, seat_role_team, jin, switched, assert_make_with_lead):
    seat_role_team.m["land"]["jin"] = jin
    if switched:
        seat_role_team.m["v2"] = {"save_push": True}
        runtime_session.ports.git.init(str(seat_role_team.repo))
        runtime_session.ports.git.set_config(str(seat_role_team.repo), "remote.origin.url", "https://host/o/r.git")
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(runtime_session.ccjin_values(seat_role_team, {"path": "lib/app"}, values["ccjin"]))
    values.update(dict.fromkeys(("lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel"), "fixture"))
    template = Path(__file__).resolve().parents[3] / "roles" / "zone-v55.md"
    text = runtime_session.render(template.read_text(), values)
    lines = text.splitlines()
    g1_lines = [line for line in lines if line.startswith("2. **The request checks and change review:**")]
    g4_lines = [line for line in lines if line.startswith("4. **Zone integration tests (ZIT), after each join:**")]
    assert len(g1_lines) == 1
    assert len(g4_lines) == 1
    g1, g4 = g1_lines[0], g4_lines[0]
    assert "`make clean`" in g4
    assert "tingclean" not in text
    where_files = next(line for line in lines if line.startswith("- Where files go:"))
    assert "`make clean`" in where_files
    assert "join" in where_files
    assert "zit" not in where_files
    join = next(line for line in lines if line.startswith("- Join the zone:"))
    leads = next(line for line in lines if line.startswith("- The lead runs only"))
    if switched:
        assert '`ccwuji save-push "<sentence>"`' in leads
        assert "hand-back" in leads
    else:
        assert "save-push" not in leads
    walls = next(line for line in lines if "Build and test only through" in line)
    folder_row = next(line for line in lines if line.startswith("| A request folder given up |"))
    folder_step = next(line for line in lines if line.startswith("9. A request folder given up:"))
    if jin == 0:
        assert "ccjin" not in text
        assert "make zone-test-one" in g1
        assert "the lead owns the granted turn" in g1
        assert "sends its test-runner" in g1
        assert "returns the receipts to the lead" in g1
        assert "the lead's hand-back" in g1
        assert "test-writers" in g1
        assert "mechanical coders" in g1
        assert "never run tests or checks of their own" in g1
        assert "red before green" in g1
        assert "never runs or waits" not in g1
        assert "make zone-test-one" in leads
        assert "on its granted turn, normally through its test-runner" in leads
    else:
        for line in (g1, join, leads):
            assert "`ccjin prove --level zut`" in line
        assert "ccjin prove --level zit" in walls
    assert "{{" not in text
    assert "partner" in join
    assert "Exit 3:" in join
    assert "refused" in join
    assert "nothing moved" in join
    assert "--force --drop --reason" in folder_row
    assert "--force --drop --reason" in folder_step
    assert_make_with_lead(lines)


def test_zone_role_keeps_make_with_the_lead(runtime_session, seat_role_team, assert_make_with_lead):
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(dict.fromkeys((
        "lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel",
        "worktree", "lane_branch", "unit_wt", "coder", "sleep_cmd", "branch_rows",
        "workdir_note", "lane_path",
    ), "fixture"))
    template = Path(__file__).resolve().parents[3] / "roles" / "zone.md"
    lines = runtime_session.render(template.read_text(), values).splitlines()
    assert_make_with_lead(lines)


@pytest.mark.parametrize("jin", [0, 2], ids=["jin-0", "jin-2"])
def test_orchestrator_role_follows_jin(runtime_session, seat_role_team, shared_files, jin):
    seat_role_team.m["land"].update(approval="scripted", jin=jin)
    seat_role_team.mirror_remote = "none"
    root = Path(__file__).resolve().parents[3] / "roles"
    shared_files.ensure_folder(runtime_session.ROLES_DIR)
    for name in ("orchestrator.md", "docs.md", "delivery-ownership.md"):
        shared_files.write_text(runtime_session.ROLES_DIR / name, (root / name).read_text())
    seat_role_team.assistants = {"Docs": {"agent": "docs"}}
    runtime_session.render_roles(seat_role_team, {"lanes": {}})
    text = shared_files.read_text(seat_role_team.home / "roles" / "orc.md")
    if jin == 0:
        assert "ccjin" not in text
    else:
        assert "`ccjin prove --level zit` passes" in text
    join = next(line for line in text.splitlines() if "join <name>`. Exit 3" in line)
    assert "partner" in join
    assert "rebased" in join
    assert "refused" in join
    assert "nothing moved" in join


@pytest.mark.parametrize("jin", [0, 2], ids=["jin-0", "jin-2"])
def test_nagatha_role_follows_jin(runtime_session, seat_role_team, jin):
    seat_role_team.m["land"]["jin"] = jin
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(dict.fromkeys(("lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel",
                                 "name", "channel"), "fixture"))
    template = Path(__file__).resolve().parents[3] / "roles" / "assistants" / "nagatha-v55.md"
    text = runtime_session.render(template.read_text(), values)
    if jin == 0:
        assert "ccjin" not in text
        assert "g7-run" in text
    else:
        assert text.count("`ccjin prove --level rit`") == 2

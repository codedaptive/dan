# codechi:test zit
import re
from contextlib import nullcontext
from pathlib import Path

import pytest

from seat_role_team import seat_role_team


def _assert_make_with_lead(lines):
    walls = next(line for line in lines if "every agent you start" in line)
    assert "on the lead's granted turn" in walls
    assert "normally through its test-runner" in walls
    assert "never run tests or checks of their own" in walls
    for line in lines:
        if re.search(r"make zone-(test-one|check|test(?![-\w]))", line):
            assert "the lead" in line.lower()
            assert "test-runner" in line
            assert not re.search(r"\b(writer|coder)s? (may|can|also|will|runs?|starts?)\b", line)


@pytest.mark.parametrize("line,expectation", [
    pytest.param("test-writers may run make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="modal"),
    pytest.param("the lead's test-runner runs make zone-test-one", nullcontext(), id="lead"),
])
def test_make_with_lead_guard(line, expectation):
    walls = "every agent you start on the lead's granted turn normally through its test-runner never run tests or checks of their own"
    with expectation:
        _assert_make_with_lead([walls, line])


@pytest.mark.parametrize("switched", [
    pytest.param(False, id="unswitched"),
    pytest.param(True, id="switched"),
])
@pytest.mark.parametrize("jin", [0, 2], ids=["jin-0", "jin-2"])
def test_zone_role_follows_jin(runtime_session, seat_role_team, jin, switched):
    seat_role_team.m["land"]["jin"] = jin
    if switched:
        seat_role_team.m["v2"] = {"save_push": True}
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(runtime_session.ccjin_values(seat_role_team, {"path": "lib/app"}, values["ccjin"]))
    values.update(dict.fromkeys(("lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel"), "fixture"))
    template = Path(__file__).resolve().parents[3] / "roles" / "zone-v55.md"
    text = runtime_session.render(template.read_text(), values)
    lines = text.splitlines()
    g1 = next(line for line in lines if line.startswith("2. **G1, G2:**"))
    g4 = next(line for line in lines if line.startswith("4. **G4, after each join:**"))
    assert "`make clean`" in g4
    assert "`make tingclean`" in g4
    where_files = next(line for line in lines if line.startswith("- Where files go:"))
    assert "`make clean`" in where_files
    assert "`make tingclean`" in where_files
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
    assert "--force --drop --reason" in folder_row
    assert "--force --drop --reason" in folder_step
    _assert_make_with_lead(lines)


def test_zone_role_keeps_make_with_the_lead(runtime_session, seat_role_team):
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(dict.fromkeys((
        "lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel",
        "worktree", "lane_branch", "unit_wt", "coder", "sleep_cmd", "branch_rows",
        "workdir_note", "lane_path",
    ), "fixture"))
    template = Path(__file__).resolve().parents[3] / "roles" / "zone.md"
    lines = runtime_session.render(template.read_text(), values).splitlines()
    _assert_make_with_lead(lines)


@pytest.mark.parametrize("jin", [0, 2], ids=["jin-0", "jin-2"])
def test_orchestrator_role_follows_jin(runtime_session, seat_role_team, shared_files, jin):
    seat_role_team.m["land"].update(approval="scripted", jin=jin)
    seat_role_team.mirror_remote = "none"
    root = Path(__file__).resolve().parents[3] / "roles"
    shared_files.ensure_folder(runtime_session.ROLES_DIR)
    for name in ("orchestrator.md", "docs.md"):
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

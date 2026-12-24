# codechi:test zut
from pathlib import Path

import pytest

from seat_role_team import seat_role_team  # noqa: F401


CASES = [
    pytest.param("command", id="validate"),
    pytest.param("absent", id="no-key"),
    pytest.param("table", id="land-validate-table"),
    pytest.param("land-string", id="land-validate-string"),
    pytest.param("blank", id="blank"),
    pytest.param("whitespace", id="whitespace"),
    pytest.param("non-string", id="non-string"),
]
FORBIDDEN = (
    "validate-run` tests", "validate-run [--once]` tests",
    "validate-run` validates", "`validate-run` tests",
)
ROLES = Path(__file__).resolve().parents[4] / "roles"


def set_case(team, case):
    if case == "table":
        team.m["land"]["validate"] = {"host": "box"}
    elif case == "land-string":
        team.m["land"]["validate"] = "make validate"
    elif case != "absent":
        team.m["validate"] = {"command": "make validate", "blank": "", "whitespace": "  ",
                              "non-string": {"command": "make validate"}}[case]


def assert_command(text):
    assert "make validate" in text
    assert "candidate" in text
    assert all(token not in text for token in FORBIDDEN)


@pytest.mark.parametrize("case", CASES)
def test_landing_note(seat_role_team, case):
    from dan.runtime.roles_landing import landing_note

    baseline = landing_note(seat_role_team)
    set_case(seat_role_team, case)
    text = landing_note(seat_role_team)
    if case == "command":
        assert_command(text)
    else:
        assert text == baseline
        assert "`validate-run` tests the tip of" in text


@pytest.mark.parametrize("case", CASES)
def test_landing_promotion_v55(runtime_session, seat_role_team, case):
    baseline = runtime_session.landing_promotion_v55(seat_role_team)
    set_case(seat_role_team, case)
    text = runtime_session.landing_promotion_v55(seat_role_team)
    if case == "command":
        assert_command(text)
    else:
        assert text == baseline
        assert f"`{runtime_session.land_cmd(seat_role_team)} validate-run` tests the tip of `main`" in text


@pytest.mark.parametrize("template", ["zone-v55.md", "assistants/nagatha-v55.md"], ids=["zone", "nagatha"])
@pytest.mark.parametrize("case", CASES)
def test_render_validation(runtime_session, seat_role_team, case, template):
    set_case(seat_role_team, case)
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(dict.fromkeys(("lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel",
                                 "name", "channel"), "fixture"))
    text = runtime_session.render((ROLES / template).read_text(), values)
    land = values["land"]
    assert "{{" not in text
    assert ("`validation#<n>`" in text) == (case != "command")
    if case == "command":
        assert_command(text)
        if template.startswith("assistants/"):
            assert f"`{land} validate-run [--once]` |" not in text
            assert "| Validate the base branch's tip |" in text
    elif template == "zone-v55.md":
        assert f"Validation (`{land} validate-run`) tests `main`'s tip." in text
    else:
        assert f"`{land} validate-run [--once]` tests the base branch's tip." in text
        assert f"| Validate the base branch's tip | `{land} validate-run [--once]` |" in text

# codechi:test zit
import pytest

from seat_role_team import seat_role_team  # noqa: F401


@pytest.mark.parametrize("mode", ["kong", "scripted", "default-seats"])
def test_approval_role_values(runtime_session, seat_role_team, mode):
    if mode == "scripted":
        seat_role_team.m["land"]["approval"] = mode
    if mode == "default-seats":
        del seat_role_team.m["seats"]
    values = runtime_session.approval_role_values(seat_role_team)
    if mode == "default-seats":
        assert values["approver"] == "Reviewer"
    elif mode == "kong":
        assert values["approver"] == "Rev-Q"
        assert values["zone_lead_spec_check"] == "Rev-Q check"
        assert values["zone_withdraw_retired"] == "its review is closed and Rev-Q (and Land-Q, when approved) are told"
        assert values["zone_rework_review"] == "Rev-Q reviews what changed."
    else:
        assert "Land-Q" in values["zone_withdraw_told"]
    assert "Nagatha" not in " ".join(values.values())
    if mode != "scripted":
        assert "Kong" not in " ".join(values.values())


@pytest.mark.parametrize("mode", ["send-back", "fix-forward"])
def test_land_role_values(runtime_session, seat_role_team, mode):
    seat_role_team.m["review"] = mode
    values = runtime_session.land_role_values(seat_role_team)
    assert values["zone_kong_review"].startswith("Rev-Q reviews the squash")
    assert "Kong" not in " ".join(values.values())
    assert "Nagatha" not in " ".join(values.values())


@pytest.mark.parametrize("version,approval,lab,expected", [
    (True, "kong", False, "approved by Rev-Q (G5) and landed by Land-Q"),
    (True, "scripted", False, "landed by Land-Q"),
    (False, "kong", False, "Rev-Q reviews each work order"),
    (False, "kong", True, "Rev-Q reviews each work order"),
])
def test_landing_note(seat_role_team, version, approval, lab, expected):
    from dan.runtime.roles_landing import landing_note

    seat_role_team.m["land"].update(v55=version, approval=approval)
    seat_role_team.lab = lab
    text = landing_note(seat_role_team)
    assert expected in text
    assert "Kong" not in text and "Nagatha" not in text


def test_landing_promotion_v55(runtime_session, seat_role_team):
    text = runtime_session.landing_promotion_v55(seat_role_team)
    assert 'message Rev-Q "ready for approval"' in text
    assert "Land-Q lands it with the next batch" in text
    assert "Kong" not in text and "Nagatha" not in text


def test_designer_landing(runtime_session, seat_role_team):
    text = runtime_session.designer_landing(seat_role_team)
    assert "the message to Rev-Q" in text
    assert "Kong" not in text and "Nagatha" not in text


@pytest.mark.parametrize("lab", [False, True], ids=["standard", "lab"])
def test_land_orc_bullets(runtime_session, seat_role_team, lab):
    seat_role_team.lab = lab
    seat_role_team.m["land"]["v55"] = False
    text = runtime_session.land_orc_bullets(seat_role_team)
    assert "Rev-Q" in text
    assert "Kong" not in text and "Nagatha" not in text


@pytest.mark.parametrize("lab", [False, True], ids=["standard", "lab"])
def test_landing_promotion(runtime_session, seat_role_team, lab):
    seat_role_team.lab = lab
    seat_role_team.m["land"]["v55"] = False
    text = runtime_session.landing_promotion(seat_role_team)
    assert "Rev-Q" in text and "Land-Q" in text
    assert "Kong" not in text and "Nagatha" not in text


@pytest.mark.parametrize("key,expected", [
    ("reviewer", "Rev-Q"), ("lander", "Land-Q"), ("security_reviewer", "Security reviewer"),
])
def test_common_values(runtime_session, seat_role_team, key, expected):
    assert runtime_session.common_values(seat_role_team)[key] == expected

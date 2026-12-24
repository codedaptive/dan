# codechi:test zit
import pytest

from seat_role_team import seat_role_render, seat_role_team  # noqa: F401


@pytest.mark.parametrize("review", ["send-back", "fix-forward"])
def test_render_orchestrator_seat_names(seat_role_team, seat_role_render, review):
    seat_role_team.m["review"] = review
    text = seat_role_render("orc.md")
    assert "Rev-Q" in text and "Land-Q" in text
    assert "Kong" not in text and "Nagatha" not in text
    assert "## House rules" in text and "`docs/hand-recipes.md`" in text

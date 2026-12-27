# codechi:test zit
from pathlib import Path

from seat_role_team import seat_role_team


def test_nagatha_rest_runs_g7_again(runtime_session, seat_role_team):
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(dict.fromkeys(("lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel",
                                 "name", "channel"), "fixture"))
    template = Path(__file__).resolve().parents[3] / "roles" / "assistants" / "nagatha-v55.md"
    text = runtime_session.render(template.read_text(), values)
    assert "no second G7" not in text
    assert text.count("the combined integration tests again in full") == 2

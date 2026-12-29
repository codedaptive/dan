# codechi:test zit
import pytest

from dan.team.team import Team


@pytest.mark.parametrize("features,expected", [
    pytest.param(["mode-stop"], ["mode-stop"], id="one-feature"),
    pytest.param(["mode-stop", "other", "mode-stop"], ["mode-stop", "other"], id="distinct-features"),
])
def test_record_disabled_feature(tmp_path, team_inputs, features, expected):
    from dan.team.team_record_disabled_feature import record_disabled_feature

    team = Team(*team_inputs(tmp_path, lanes=["alpha"], env={"HOME": str(tmp_path)}))
    team.update_state("alpha", {"sid": "existing", "other": {"kept": True}})
    team.update_state("orc", {"sid": "other-seat"})
    for feature in features:
        record_disabled_feature(team, "alpha", feature)

    state = team.load_state()
    assert state["alpha"] == {"sid": "existing", "other": {"kept": True}, "disabled_features": expected}
    assert state["orc"] == {"sid": "other-seat"}

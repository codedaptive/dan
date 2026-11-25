import pytest

from conftest import integration_only
from deck_support import ReadOnlyHerdr, landing_scenario
from codeteam2.deck import collect


@integration_only
@pytest.mark.parametrize(("case", "want"), [
    pytest.param("records", {"review_waiting": 1, "review_oldest_s": 3600.0, "held": 2,
                             "promoted_age_s": 300.0}, id="review-holds-promote-publish"),
    pytest.param("absent", None, id="no-land-folder"),
    pytest.param("invalid", {"review_waiting": 1, "review_oldest_s": 3600.0, "held": 0,
                             "promoted_age_s": None}, id="invalid-queue-entry"),
    pytest.param("running", {"review_waiting": 0, "review_oldest_s": None, "held": 0,
                             "promoted_age_s": None}, id="live-integration-stage"),
    pytest.param("home", {"review_waiting": 1, "review_oldest_s": 3600.0, "held": 0,
                          "promoted_age_s": None}, id="no-worktree-root-lands-under-home"),
])
def test_collect_landing(tmp_path, case, want):
    with landing_scenario(tmp_path, case) as (dirs, ps):
        snapshot = collect.collect(now=1_700_000_000, herdr=ReadOnlyHerdr([], []),
                                   ps_text=ps, tasks_dir=tmp_path / "tasks", **dirs)
    assert len(snapshot["teams"]) == 1
    team = snapshot["teams"][0]
    if case != "home":
        assert team["root"] == str(tmp_path / "team-tessa")
    if want is None:
        assert "landing" not in team
    else:
        assert team["landing"] == want


@integration_only
@pytest.mark.parametrize("case", [
    pytest.param("team-scope", id="running-batch-scoped-to-team"),
    pytest.param("damaged", id="damaged-records-isolated"),
])
def test_collect_landing_two_teams(tmp_path, case):
    with landing_scenario(tmp_path, case) as (dirs, ps):
        snapshot = collect.collect(now=1_700_000_000, herdr=ReadOnlyHerdr([], []),
                                   ps_text=ps, tasks_dir=tmp_path / "tasks", **dirs)
    teams = {team["name"]: team for team in snapshot["teams"]}
    assert set(teams) == {"tessa", "alpha"}
    assert teams["tessa"]["landing"] == {"review_waiting": 1, "review_oldest_s": 3600.0,
                                         "held": 0, "promoted_age_s": None}
    assert teams["alpha"]["landing"]["review_waiting"] == 0
    assert teams["alpha"]["landing"]["held"] == 0

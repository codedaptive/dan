from conftest import deck_inputs
import pytest

from conftest import integration_only
from dan.testing.deck import ReadOnlyHerdr
from deck_support import landing_scenario
from dan.deck.collect import snapshot as collect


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
        snapshot = collect.collect(deck_inputs(), now=1_700_000_000, herdr=ReadOnlyHerdr([], []),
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
@pytest.mark.parametrize(("case", "tessa_landing", "alpha_waiting"), [
    pytest.param("team-scope", {"review_waiting": 1, "review_oldest_s": 3600.0,
                               "held": 0, "promoted_age_s": None}, 0,
                 id="running-batch-scoped-to-team"),
    pytest.param("damaged", {"review_waiting": 1, "review_oldest_s": 3600.0,
                            "held": 0, "promoted_age_s": None}, 0,
                 id="damaged-records-isolated"),
    pytest.param("manifest-conflict", {"review_waiting": 1, "review_oldest_s": 3600.0,
                                      "held": 0, "promoted_age_s": None}, 0,
                 id="stage-team-overrides-process-args"),
    pytest.param("unscoped-no-manifest", {"review_waiting": 0, "review_oldest_s": None,
                                         "held": 0, "promoted_age_s": None}, 0,
                 id="unscoped-stage-without-process-manifest"),
    pytest.param("dead-stage", {"review_waiting": 1, "review_oldest_s": 3600.0,
                               "held": 0, "promoted_age_s": None}, 1,
                 id="dead-stage-does-not-hide-waiting"),
    pytest.param("non-string-team", {"review_waiting": 1, "review_oldest_s": 3600.0,
                                    "held": 0, "promoted_age_s": None}, 1,
                 id="non-string-team-does-not-hide-waiting"),
])
def test_collect_landing_two_teams(tmp_path, case, tessa_landing, alpha_waiting):
    with landing_scenario(tmp_path, case) as (dirs, ps):
        snapshot = collect.collect(deck_inputs(), now=1_700_000_000, herdr=ReadOnlyHerdr([], []),
                                   ps_text=ps, tasks_dir=tmp_path / "tasks", **dirs)
    teams = {team["name"]: team for team in snapshot["teams"]}
    assert set(teams) == {"tessa", "alpha"}
    assert teams["tessa"]["landing"] == tessa_landing
    assert teams["alpha"]["landing"]["review_waiting"] == alpha_waiting
    assert teams["alpha"]["landing"]["held"] == 0

# codechi:test zut
import pytest

from dan.model.team import Session
from dan.team.team import Team


@pytest.mark.parametrize("product", [
    pytest.param(None, id="missing"),
    pytest.param("", id="blank"),
])
def test_team_product_falls_back_to_manifest_stem(tmp_path, team_inputs, product):
    manifest, settings, ports = team_inputs(
        tmp_path, env={"HOME": str(tmp_path)}, lanes=["alpha"], assistants={"Backporter": {"external": True}},
        manifest={"product": product} if product is not None else None,
    )
    if product is None:
        ports.seats.data.manifest.pop("product")
    team = Team(manifest, settings, ports)

    assert team.product == "team"
    assert team.answering("Backporter")[0].agent == "team-backporter"


def test_sessions(external_seat_team):
    assert [seat.key for seat in external_seat_team.sessions()] == ["orc", "Helper", "alpha"]


@pytest.mark.parametrize("name,expected_session,expected_managed", [
    pytest.param("orc", ("orc", "staff"), ("orc", "staff"), id="orc"),
    pytest.param("Helper", ("Helper", "staff"), ("Helper", "staff"), id="helper"),
    pytest.param("alpha", ("alpha", "lane"), ("alpha", "lane"), id="alpha"),
    pytest.param("Backporter", ("Backporter", "staff", "fixture-backporter", "backporter"), None, id="backporter"),
    pytest.param("backporter", ("Backporter", "staff", "fixture-backporter", "backporter"), None, id="backporter-lower"),
    pytest.param("Drifter", ("Drifter", "staff", "fixture-drifter", None), None, id="drifter"),
    pytest.param("unknown", None, None, id="unknown"),
])
def test_session_and_managed(external_seat_team, tmp_path, name, expected_session, expected_managed):
    session = external_seat_team.session(name)
    if expected_session is None:
        assert session is None
    elif len(expected_session) == 2:
        assert session is not None
        assert (session.key, session.kind) == expected_session
    else:
        key, kind, agent, home = expected_session
        assert session == Session(key, key, kind, agent, tmp_path, tmp_path / home if home else None)

    managed = external_seat_team.managed(name)
    if expected_managed is None:
        assert managed is None
    else:
        assert managed is not None
        assert (managed.key, managed.kind) == expected_managed
        assert managed == session


@pytest.mark.parametrize("name,expected,manifest,assistants", [
    pytest.param("Orchestrator-alpha", "orc", {"seats": {"orchestrator": "Orchestrator-alpha", "coordinator": "Orchestrator"}}, {}, id="shared-display"),
    pytest.param("orc", "orc", {"seats": {"orchestrator": "Orchestrator-alpha", "coordinator": "Orchestrator"}}, {}, id="orc-key"),
    pytest.param("alpha", "alpha", {"seats": {"orchestrator": "Orchestrator-alpha", "coordinator": "Orchestrator"}}, {}, id="alpha-key"),
    pytest.param("alpha", "alpha", {"seats": {"orchestrator": "alpha"}}, {}, id="key-before-display"),
    pytest.param("coordinator-alpha", "Coordinator-alpha", {}, {"Coordinator-alpha": {"external": True}},
                 id="assistant-before-lane"),
])
def test_session_shared_display(tmp_path, team_inputs, name, expected, manifest, assistants):
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, lanes=["alpha"], manifest=manifest, assistants=assistants))
    if manifest == {"seats": {"orchestrator": "alpha"}}:
        assert team.session("orc").display == "alpha"
    assert team.session(name).key == expected

# codechi:test zit
import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders.membership import request_partners
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("partners, expected", [
    pytest.param(["runners/gone"], ["runners"], id="gone"),
    pytest.param(["store/live"], ["store/live"], id="open"),
    pytest.param(["edges"], ["edges"], id="zone"),
])
def test_request_partners_gone_request_is_its_zone(partners, expected):
    ports = folder_case()
    team = RequestTeam(ports)
    team.save_wo(dict(wo="cli-req", zone="cli", partners=partners))
    if partners == ["store/live"]:
        tree = team.root / "wo/store/live"
        team.save_wo(dict(wo="live", zone="store", tree=str(tree)))
        ports.files.ensure_folder(tree)
    assert request_partners(ports, team, "cli", "cli-req") == expected

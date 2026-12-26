# codechi:test zut
from argparse import Namespace

import pytest

from dan.cli.resolve_and_route_away import resolve_and_route_away
from dan.testing.commands import commands

pytestmark = pytest.mark.usefixtures("no_live_teams")


@pytest.mark.parametrize("kind", ["REPORT", "report", "RePoRt"])
def test_resolve_and_route_away_report(tmp_path, kind):
    ports = commands()
    ports.route_away.return_value = True
    args = Namespace(cmd="say", manifest="team.toml", type=kind)
    assert resolve_and_route_away(ports, args, tmp_path, ["say", "team.toml"]) is False
    ports.route_away.assert_not_called()

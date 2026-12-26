# codechi:test zut
import pytest

from dan.deck.collect.snapshot import collect
from dan.testing import scheduler as loop
from dan.testing.deck import ReadOnlyHerdr, fake_deck


@pytest.mark.parametrize("metrics_dir,expected", [
    pytest.param("~nosuchuser/metrics", [], id="unknown-user-metrics"),
])
def test_collect(metrics_dir, expected):
    ports = fake_deck()
    teams = loop.root / "empty-teams"
    ports.files.ensure_folder(teams)
    snap = collect(ports, teams_dir=teams, herdr=ReadOnlyHerdr([], []), ps_text="", metrics_dir=metrics_dir)
    assert snap["teams"] == expected

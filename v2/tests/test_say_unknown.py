"""`unknown_names` lists the names in a `say` that would reach no one (D496). A unit test (rule 11): the team is a fake
with the three methods it reads."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.say_unknown import unknown_names  # noqa: E402

ORC = SimpleNamespace(key="orc")
KONG = SimpleNamespace(key="kong")
LANE = SimpleNamespace(key="v2")


class FakeTeam:
    def is_user(self, to):
        return to.strip().lower() == "bob"

    def session(self, name):
        return {"Orc-Codeteam": ORC, "Kong": KONG, "v2": LANE}.get(name)

    def resolve_recipient(self, to, channel):
        return self.session(to) or self.session(channel) or ORC


def no_other_team(_name):
    return False


@pytest.mark.parametrize("names, sender, channel, other_team, expected", [
    pytest.param(["Orc-Codeteam-jj"], ORC, "general", no_other_team, ["Orc-Codeteam-jj"], id="fallback-to-sender"),
    pytest.param(["Kong", "Designer-Codeteam", "Orc-Codeteam-jj"], ORC, "general", no_other_team,
                 ["Designer-Codeteam", "Orc-Codeteam-jj"], id="unknown-in-order"),
    pytest.param(["codeteam", "creator", "Creator", "Bob", "Orc-Moot"], ORC, "general",
                 lambda n: n == "Orc-Moot", [], id="special-recipients"),
    pytest.param(["Orc-Codeteam-jj"], KONG, "general", no_other_team, [], id="fallback-to-orc"),
    pytest.param(["Orc-Codeteam-jj"], ORC, "v2", no_other_team, [], id="fallback-to-lane"),
    pytest.param(["Orc-Codeteam-jj"], None, "general", no_other_team, [], id="no-sender"),
    pytest.param(["Orc-Codeteam"], ORC, "general", no_other_team, [], id="sender-by-name"),
])
def test_unknown_names(names, sender, channel, other_team, expected):
    assert unknown_names(FakeTeam(), names, sender, channel, other_team) == expected

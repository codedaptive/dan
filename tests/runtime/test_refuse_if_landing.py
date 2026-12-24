# codechi:test zut
import pytest

from dan.runtime.doors.checks import refuse_if_landing


class FakeTeam:
    def __init__(self, manifest_data):
        self.m = manifest_data
        self.manifest = "/x/team.toml"


@pytest.mark.parametrize("manifest_data", [{}, {"land": {"enabled": False}}], ids=["absent", "disabled"])
def test_refuse_if_landing_allows_teams_without_landing(manifest_data):
    assert refuse_if_landing(FakeTeam(manifest_data), "integrate") is None


def test_refuse_push_up_message_is_unchanged():
    with pytest.raises(SystemExit) as exc:
        refuse_if_landing(FakeTeam({"land": {"enabled": True, "v55": False}}), "push-up")

    assert str(exc.value) == (
        "push-up is off for this team: it lands with ccdan land (spec v5). "
        "Queue a finished work order with: codeteam-land /x/team.toml land <work order>"
    )

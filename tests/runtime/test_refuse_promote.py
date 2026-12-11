
import pytest


class FakeTeam:
    def __init__(self, manifest_data):
        self.m = manifest_data
        self.manifest = "/x/team.toml"


def test_promote_refuses_land_team_before_loading(runtime_codeteam, monkeypatch):
    calls = []

    def unexpected_load(*args, **kwargs):
        calls.append("load_team")
        pytest.fail("load_team called before promote refusal")

    def unexpected_worktree(*args, **kwargs):
        calls.append("tier_worktree")
        pytest.fail("tier_worktree called before promote refusal")

    monkeypatch.setattr(runtime_codeteam, "load_team", unexpected_load)
    monkeypatch.setattr(runtime_codeteam, "tier_worktree", unexpected_worktree)

    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.cmd_promote(FakeTeam({"land": {"enabled": True}}), None)

    message = str(exc.value)
    assert message.startswith("promote is off for this team: it lands with codeteam-land (spec v5).")
    assert "codeteam-land /x/team.toml promote" in message
    assert "land <work order>" not in message
    assert calls == []


@pytest.mark.parametrize("manifest_data", [{}, {"land": {"enabled": False}}], ids=["absent", "disabled"])
def test_refuse_promote_allows_teams_without_landing(runtime_codeteam, manifest_data):
    assert runtime_codeteam.refuse_if_landing(FakeTeam(manifest_data), "promote") is None


def test_refuse_push_up_message_is_unchanged(runtime_codeteam):
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.refuse_if_landing(FakeTeam({"land": {"enabled": True}}), "push-up")

    assert str(exc.value) == (
        "push-up is off for this team: it lands with codeteam-land (spec v5). "
        "Queue a finished work order with: codeteam-land /x/team.toml land <work order>"
    )

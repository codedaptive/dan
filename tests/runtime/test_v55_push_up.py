# codechi:test zit
import pytest

from dan.runtime.doors.post_pushed import post_pushed


@pytest.mark.parametrize("guard,assistants,guard_per,posted", [
    ("Kong", {"Kong": {}}, "push", True),
    ("", {"Kong": {}}, "push", False),
    ("Kong", {}, "push", False),
    ("Kong", {"Kong": {}}, "feature", False),
])
def test_post_pushed(runtime_session, shared_files, team, guard, assistants, guard_per, posted):
    team.guard, team.assistants, team.guard_per = guard, assistants, guard_per
    team.target, team.exchange = "develop", "exchange"
    team.orc_name = lambda: "Orchestrator"
    team.lane_channel = lambda lane: team.root / "channels" / f"{lane}.log"
    team.assistant_channel = lambda name: team.root / "channels" / f"{name}.log"
    team.general = team.root / "channels" / "general.log"
    awaits = team.ledger("web") / "awaits.txt"
    shared_files.ensure_folder(awaits.parent)
    shared_files.write_text(awaits, "other\nfeature-one\n")
    record = {"lanes": {"cli": {}, "web": {}}}

    post_pushed(runtime_session, team, record, "cli", "feature-one", "abc1234567", "Ship it")

    assert shared_files.read_text(team.lane_channel("cli")).strip().split(" | ")[1:] == [
        "Coordinator-cli", "PUSHED Orchestrator", "abc1234567 feature feature-one: Ship it"]
    assert shared_files.read_text(team.general).strip().split(" | ")[1:] == [
        "Coordinator-cli", "PUSHED Orchestrator",
        "cli pushed feature feature-one to develop as abc1234567; lanes waiting on it run pull-down"]
    assert shared_files.read_text(team.lane_channel("web")).strip().split(" | ")[1:] == [
        "Coordinator-cli", "NOTE Coordinator-web", "feature feature-one is on develop: run pull-down"]
    assert shared_files.read_text(awaits) == "other\n"
    channel = team.assistant_channel("Kong")
    assert shared_files.exists(channel) == posted
    if posted:
        assert shared_files.read_text(channel).strip().split(" | ")[1:] == [
            "Coordinator-cli", "REQUEST Kong", "review abc1234567 on exchange: lane cli, feature feature-one: Ship it"]

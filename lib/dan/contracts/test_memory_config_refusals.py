# codechi:test zit
import pytest

from dan.model.decision import Decision
from dan.model.milestone_status import MilestoneStatus
from dan.model.team_memory_error import TeamMemoryError


def test_config_refusal_leaves_store(refusal_leg) -> None:
    store, refusals, snapshot = refusal_leg
    store.decide(Decision("Plan", "2026-01-01", "A", "Proceed"))
    store.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))
    before = snapshot()
    for name, token, refuse in refusals:
        try:
            with pytest.raises(TeamMemoryError) as error:
                refuse()
        except pytest.fail.Exception:
            pytest.fail(f"{name} did not refuse")
        assert token in str(error.value), f"{name}: {error.value}"
        assert snapshot() == before, f"{name} changed the store"

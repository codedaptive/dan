"""Shared queue_batch → land stage_admit → queue_rows/running_batch_wos, for real."""
import os

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="cross-zone integration only",
)


def test_batch_record_team_isolates_tagged_batches_and_keeps_legacy_waits(batch_record_teams):
    case = batch_record_teams
    assert case.waits() == ("the batch now running", "its turn (reviewed, 0 ahead)")
    with case.land.stage_admit("Stage 2", "integration step of same-order", qdir=case.qdir):
        assert case.waits() == ("the batch now running", "the batch now running")

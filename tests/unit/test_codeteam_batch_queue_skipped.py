# codechi:test zut
import pytest

from dan.integration.queue_batch import queue_batch


@pytest.mark.parametrize("skip", ["compile", "integration"])
def test_skipped_step_is_no_failure(fixture, skip):
    f = fixture
    f.state["skip"] = skip
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [call.kwargs.get("group") for call in f.land.step_results.call_args_list] == ["compile", "integration"]
    assert [name for name, _ in f.landed] == ["a", "b"]
    f.land.integration_send_back.assert_not_called()

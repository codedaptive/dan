# codechi:test zut
from unittest.mock import Mock, call

import pytest

from dan.buildq.runner.job_jin import JobJin


@pytest.mark.parametrize("second_id,second_root,shared", [
    pytest.param("operation-1", "first", True, id="retry-same-operation"),
    pytest.param("operation-2", "first", False, id="new-operation-same-ticket"),
    pytest.param("operation-1", "second", False, id="same-operation-changed-root"),
])
def test_job_jin_start_prove(ports, tmp_path, second_id, second_root, shared):
    roots = {"first": tmp_path / "worktree" / "nested", "second": tmp_path / "other"}
    env = {"PATH": "", "ZONE_CCJIN": "/tools/ccjin", "CODETEAM_BUILDQ_TICKET": "ticket-1"}
    ports.ting_sync = Mock(side_effect=[Mock(), Mock()])
    adapters = [Mock(), Mock()]
    adapters[0].start_prove.return_value = 101
    adapters[1].start_prove.return_value = 102
    jin_for = Mock(side_effect=adapters)
    jin = JobJin(ports, jin_for)
    options = {"level": "zut", "log": "job.log", "nice": 5}

    first = jin.start_prove(roots["first"], env=env, operation_id="operation-1", **options)
    second = jin.start_prove(roots[second_root], env=env, operation_id=second_id, **options)

    assert (first, second) == (101, 102)
    assert jin_for.call_count == 2
    first_batch = jin_for.call_args_list[0].kwargs["sync"]
    second_batch = jin_for.call_args_list[1].kwargs["sync"]
    assert (first_batch is second_batch) is shared
    assert jin_for.call_args_list == [call("/tools/ccjin", sync=first_batch),
                                     call("/tools/ccjin", sync=second_batch)]
    assert ports.ting_sync.call_args_list == ([call("operation-1")] if shared else
                                             [call("operation-1"), call(second_id)])
    adapters[0].start_prove.assert_called_once_with(roots["first"], env=env, **options)
    adapters[1].start_prove.assert_called_once_with(roots[second_root], env=env, **options)

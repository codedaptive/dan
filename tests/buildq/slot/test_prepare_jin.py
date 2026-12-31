# codechi:test zut
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from dan.buildq.slot.prepare_jin import prepare_jin


@pytest.mark.parametrize("name,args,ready,expected_sync", [
    pytest.param("ccjin", ["prove", "--level", "zut"], True, True, id="prove"),
    pytest.param("ccjin", ["prove", "--plan"], True, True, id="plan"),
    pytest.param("ccjin", ["tests-for", "lib/a.py"], True, True, id="tests-for"),
    pytest.param("/tools/ccjin", ["prove", "--level", "zut"], True, True, id="absolute-prove"),
    pytest.param("/tools/ccjin", ["tests-for", "lib/a.py"], True, True, id="absolute-tests-for"),
    pytest.param("ccjin", ["prove", "--level", "zut"], False, True, id="unavailable"),
    pytest.param("ccjin", ["prove", "--help"], True, False, id="help"),
    pytest.param("ccjin", ["version"], True, False, id="version"),
    pytest.param("cargo", ["test"], True, False, id="unrelated"),
])
def test_prepare_jin(ports, tmp_path, name, args, ready, expected_sync):
    ports.cwd = tmp_path / "detached" / "nested"
    ports.env.update({"CODETEAM_BUILDQ_TICKET": "same-ticket", "EXAMPLE": "child-value"})
    ports.clock.new_sid = Mock(side_effect=["operation-1", "operation-2"])
    batches = [Mock(), Mock()]
    for batch in batches:
        batch.before_slot.return_value = ready
    ports.ting_sync = Mock(side_effect=batches)

    results = [prepare_jin(ports, name, args) for _ in range(2)]

    if not expected_sync:
        assert results == [None, None]
        ports.clock.new_sid.assert_not_called()
        ports.ting_sync.assert_not_called()
        return
    assert ports.clock.new_sid.call_count == 2
    assert ports.ting_sync.call_args_list == [call("operation-1", ports.env), call("operation-2", ports.env)]
    for batch in batches:
        batch.before_slot.assert_called_once_with(Path(ports.cwd), ports.env)
    if ready:
        assert results == [None, None]
    else:
        for result in results:
            assert isinstance(result, tuple) and len(result) == 2
            code, line = result
            assert code == 7
            assert isinstance(line, str) and line

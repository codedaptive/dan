# codechi:test zit
from unittest.mock import Mock

import pytest
from dan.model.errors import JjError
from dan.runtime.policy import history_problem


@pytest.mark.parametrize("problem", [None, "unknown history", "land must be a table"])
def test_history_problem(runtime_session, tmp_path, problem):
    ports = runtime_session.ports
    ports.history = Mock(side_effect=JjError(problem) if problem else None)
    manifest = tmp_path / "team.toml"
    assert history_problem(ports, manifest) == problem
    ports.history.assert_called_once_with(str(manifest))

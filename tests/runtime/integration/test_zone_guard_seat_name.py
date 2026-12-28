# codechi:test zit
from dan.paths.env_name import env_name
import pytest
from dan.hooks.session import Session
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("contents,expected", [
    pytest.param('[seats]\norchestrator = "X"\n', "X", id="named-seat"),
    pytest.param('product = "example"\n', "Orchestrator", id="no-seats"),
    pytest.param(None, "Orchestrator", id="missing-manifest"),
])
def test_config_orchestrator_seat_name(contents, expected):
    config = Session(**hook_inputs({env_name('CODETEAM_MANIFEST'): "/team.toml"}))
    if contents is not None:
        config.ports.files.write(config.manifest, contents)
    assert config.ORC == expected

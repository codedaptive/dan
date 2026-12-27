# codechi:test zit
import pytest

from dan.hooks.zone_guard.apply_alias import apply_alias
from dan.hooks.zone_guard.refuse_include_gate import refuse_include_gate
from dan.hooks.zone_guard.refuse_program_keys import refuse_program_keys
from dan.hooks.zone_guard.refuse_scratch_commit import refuse_scratch_commit
from dan.hooks.zone_guard.refuse_ssh_command import refuse_ssh_command
from dan.model.errors import Denied
from zone_guard_config_seats import config_seat

_ROUTES = {
    "apply_alias": lambda ctx, cwd: apply_alias(ctx, ["x"], 0, {}, cwd, reads_stdin=False),
    "scratch_commit": lambda ctx, cwd: refuse_scratch_commit(ctx, ["x"], 0, [cwd], {}, {}, True, None),
    "include_gate": lambda ctx, cwd: refuse_include_gate(ctx, ["x"], cwd, {}, ([cwd], 0, [], [])),
    "program_keys": lambda ctx, cwd: refuse_program_keys(ctx, ["x"], ["x"], cwd, {}),
    "ssh": lambda ctx, cwd: refuse_ssh_command(ctx, ["x"], cwd, {}, packages_only=False),
}


@pytest.mark.parametrize("route,seat", [
    pytest.param("apply_alias", "zoned", id="failed-read-apply-alias"),
    pytest.param("scratch_commit", "zoned", id="failed-read-scratch-commit"),
    pytest.param("include_gate", "orc", id="failed-read-include-gate"),
    pytest.param("program_keys", "zoned", id="failed-read-program-keys"),
    pytest.param("ssh", "zoned", id="failed-read-ssh"),
])
def test_failed_read_routes(tmp_path, route, seat):
    ctx, cwd, _ = config_seat(tmp_path, seat)
    ctx.ports.git.init(cwd)
    ctx.ports.git.missing_folders.add(cwd)
    with pytest.raises(Denied) as error:
        _ROUTES[route](ctx, cwd)
    assert "git `x`" in str(error.value)
    assert "128" in str(error.value)

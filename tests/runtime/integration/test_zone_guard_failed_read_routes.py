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
    "apply_alias": lambda ctx, cwd, args: apply_alias(ctx, args, len(args) - 1, {}, cwd, reads_stdin=False),
    "scratch_commit": lambda ctx, cwd, args: refuse_scratch_commit(
        ctx, args, len(args) - 1, [cwd], {}, {}, True, None),
    "include_gate": lambda ctx, cwd, args: refuse_include_gate(
        ctx, args, cwd, {}, ([cwd], len(args) - 1, [], [])),
    "program_keys": lambda ctx, cwd, args: refuse_program_keys(ctx, args, args, cwd, {}),
    "ssh": lambda ctx, cwd, args: refuse_ssh_command(ctx, args, cwd, {}, packages_only=False),
}


@pytest.mark.parametrize("route,seat,args", [
    pytest.param("apply_alias", "zoned", ["x"], id="failed-read-apply-alias"),
    pytest.param("scratch_commit", "zoned", ["x"], id="failed-read-scratch-commit"),
    pytest.param("include_gate", "orc", ["x"], id="failed-read-include-gate"),
    pytest.param("program_keys", "zoned", ["x"], id="failed-read-program-keys"),
    pytest.param("ssh", "zoned", ["x"], id="failed-read-ssh"),
    *(pytest.param(route, seat, ["-C", "~/r", "x"], id=f"failed-read-tilde-{route.replace('_', '-')}")
      for route, seat in (("apply_alias", "zoned"), ("scratch_commit", "zoned"), ("include_gate", "orc"))),
])
def test_failed_read_routes(tmp_path, route, seat, args):
    ctx, cwd, _ = config_seat(tmp_path, seat)
    ctx.state.TILDE_QUOTES = {"~/r": False}
    ctx.state.ASSIGNED = {}
    ctx.ports.git.init(cwd)
    ctx.ports.git.missing_folders.add(cwd)
    with pytest.raises(Denied) as error:
        _ROUTES[route](ctx, cwd, args)
    assert "git `x`" in str(error.value)
    assert "128" in str(error.value)

# codechi:test zit
import pytest

from dan.hooks.zone_guard.apply_alias import apply_alias
from dan.hooks.zone_guard.refuse_scratch_commit import refuse_scratch_commit
from dan.hooks.zone_guard.refuse_ssh_command import refuse_ssh_command
from dan.model.errors import Denied
from zone_guard_config_seats import config_seat


@pytest.mark.parametrize("route", [
    pytest.param("apply_alias", id="failed-read-apply-alias"),
    pytest.param("scratch_commit", id="failed-read-scratch-commit"),
    pytest.param("ssh", id="failed-read-ssh"),
])
def test_failed_read_routes(tmp_path, route):
    ctx, cwd, _ = config_seat(tmp_path, "zoned")
    ctx.ports.git.init(cwd)
    ctx.ports.git.missing_folders.add(cwd)
    if route == "apply_alias":
        assert apply_alias(ctx, ["x"], 0, {}, cwd, reads_stdin=False) is None
    elif route == "scratch_commit":
        assert refuse_scratch_commit(ctx, ["x"], 0, [cwd], {}, {}, True, None) is None
    else:
        with pytest.raises(Denied) as error:
            refuse_ssh_command(ctx, ["x"], cwd, {}, packages_only=False)
        assert "git `x`" in str(error.value)
        assert "128" in str(error.value)

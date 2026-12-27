# codechi:test zit
import pytest

from dan.model.errors import Denied
from zone_guard_config_seats import check_config_write, config_seat


@pytest.mark.parametrize("seat", ["orc", "packages-lane"])
@pytest.mark.parametrize("command,refused,check_orc_wording", [
    pytest.param("HOME='$X' git zap", ("`HOME`",), True, id="unreadable-home-alias"),
    pytest.param("git -C ~+/r zap", ("`~+/r`",), True, id="unreadable-dir-stack-c-alias"),
    pytest.param("GIT_DIR='$X' git zap", ("`GIT_DIR`",), True, id="unreadable-git-dir-alias"),
    pytest.param("git --config-env=alias.zap=V zap", ("`--config-env=alias.zap=V`",), True,
                 id="unset-config-env-alias"),
    pytest.param('git -c "$K=f" status', ("`$K=f`",), False, id="shell-built-config-key"),
    pytest.param("GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0='$K' GIT_CONFIG_VALUE_0=f git status",
                 ("`GIT_CONFIG_KEY_0`",), False, id="unreadable-count-key"),
    pytest.param('git -c user.name="$N" status', False, False, id="readable-key-shell-value"),
])
def test_unreadable_git_config(tmp_path, seat, command, refused, check_orc_wording):
    setup = config_seat(tmp_path, seat)
    if seat == "orc" and check_orc_wording:
        ctx, cwd, _ = setup
        with pytest.raises(Denied) as error:
            ctx.check_command(ctx, command, cwd)
        for token in refused:
            assert token in str(error.value)
        assert "a lane may not" not in str(error.value)
    else:
        check_config_write(setup, command, refused)

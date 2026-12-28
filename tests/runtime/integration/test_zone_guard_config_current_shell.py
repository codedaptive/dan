# codechi:test zit
import pytest

from zone_guard_config_seats import check_config_write, config_seat

_PAIRS = "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=x"


@pytest.mark.parametrize("seat,command,refused", [
    *[
        pytest.param(seat, command, refused, id=f"{seat}-{name}")
        for seat in ("kong", "zoned")
        for name, command, refused in (
            ("cs-emulate-echo-export", 'emulate sh -c "export GIT_CONFIG_GLOBAL=/tmp/g; echo $(true)"; git status', "GIT_CONFIG_GLOBAL"),
            ("cs-emulate-plain-export", 'emulate sh -c "export GIT_CONFIG_GLOBAL=/tmp/g"; git status', "GIT_CONFIG_GLOBAL"),
            ("cs-eval-allexport", f"frob \"eval 'set -a'; {_PAIRS}; make build\"", "`make`"),
            ("cs-emulate-control", "emulate sh -c 'echo hi'; git status", False),
            ("cs-eval-unset-control", f"frob \"eval 'set +a'; {_PAIRS}; make build\"", False),
            ("sh-c-export-frob-single-export", "frob 'export GIT_CONFIG_GLOBAL=/tmp/g; echo $(git status)'", "GIT_CONFIG_GLOBAL"),
        )
    ],
    pytest.param("kong", 'emulate sh -c "export GIT_CONFIG_GLOBAL=/tmp/g; make $(true)"; git status',
                 "GIT_CONFIG_GLOBAL", id="kong-cs-emulate-make-export"),
    pytest.param("kong", f"frob \"eval 'set -o allexport'; {_PAIRS}; make build\"", "`make`",
                 id="kong-cs-eval-allexport-o"),
    pytest.param("kong", f"frob \"X='set -a'; eval \\\"\\$X\\\"; {_PAIRS}; make build\"", "`make`",
                 id="kong-cs-eval-dynamic-allexport"),
    pytest.param("zoned", 'sched +1 "export GIT_CONFIG_GLOBAL=/tmp/g; echo $(true)"; git status',
                 "GIT_CONFIG_GLOBAL", id="zoned-cs-sched-echo-export"),
    pytest.param("zoned", 'sched +1 "echo $(true)"; git status', False, id="zoned-cs-sched-control"),
])
def test_config_write_current_shell(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)

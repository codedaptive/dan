import pytest

from zone_guard_config_seats import check_config_write, config_seat


@pytest.mark.parametrize("seat,command,extra,refused", [
    pytest.param("designer", "PARALLEL_SHELL=/tmp/x sem echo x", {}, ("with `PARALLEL_SHELL` set",), id="eval_setters-designer-shell-sem"),
    pytest.param("kong", "PARALLEL_SHELL=/tmp/x sem echo x", {}, ("with `PARALLEL_SHELL` set",), id="eval_setters-kong-shell-sem"),
    pytest.param("designer", "export PARALLEL_SHELL=/tmp/x; parallel echo ::: a", {}, ("with `PARALLEL_SHELL` set",), id="eval_setters-designer-shell-export"),
    pytest.param("kong", "export PARALLEL_SHELL=/tmp/x; parallel echo ::: a", {}, ("with `PARALLEL_SHELL` set",), id="eval_setters-kong-shell-export"),
    pytest.param("designer", "read PARALLEL <<< x; parallel echo ::: a", {"PARALLEL": ""}, ("with `PARALLEL` set",), id="eval_setters-designer-session-empty-read"),
    pytest.param("zoned", "read PARALLEL <<< x; parallel echo ::: a", {"PARALLEL": ""}, ("with `PARALLEL` set",), id="eval_setters-zoned-session-empty-read"),
    pytest.param("designer", "parallel echo ::: a", {"PARALLEL": ""}, False, id="eval_setters-designer-session-empty-control"),
    *[
        pytest.param(seat, command, {}, refused, id=f"setter_forms-{seat}-{name}")
        for seat in ("zoned", "kong")
        for name, command, refused in (
            ("eval-prefix-read", 'export PARALLEL=; PARALLEL=x eval "read PARALLEL <<< --jobs"; parallel echo ::: a', ("with `PARALLEL` set",)),
            ("eval-prefix-assign", 'export PARALLEL=; PARALLEL=x eval "PARALLEL=--jobs"; parallel echo ::: a', ("with `PARALLEL` set",)),
            ("sh-eval-prefix-assign", '''export PARALLEL=; /bin/sh -c 'PARALLEL=x eval "PARALLEL=--jobs"'; parallel echo ::: a''', ("with `PARALLEL` set",)),
            ("eval-prefix-runs-parallel", "export PARALLEL=; PARALLEL=--jobs eval 'parallel echo ::: a'", ("with `PARALLEL` set",)),
            ("gitdir-eval-prefix-assign", 'export GIT_DIR=/tmp/kong-lane.git; GIT_DIR=/tmp/kong-a eval "GIT_DIR=/tmp/kong-evil"; git frob', ("with `GIT_DIR` set from",)),
            ("gitdir-eval-prefix-read", 'export GIT_DIR=/tmp/kong-lane.git; GIT_DIR=/tmp/kong-a eval "read GIT_DIR <<< /tmp/kong-evil"; git frob', ("with `GIT_DIR` set from",)),
            ("gitdir-control", "export GIT_DIR=/tmp/kong-lane.git; git frob", False),
        )
    ],
])
def test_parallel_setters_by_seat(tmp_path, seat, command, extra, refused):
    setup = config_seat(tmp_path, seat)
    setup[0].env.update(extra)
    check_config_write(setup, command, refused)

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
])
def test_parallel_setters_by_seat(tmp_path, seat, command, extra, refused):
    setup = config_seat(tmp_path, seat)
    setup[0].env.update(extra)
    check_config_write(setup, command, refused)

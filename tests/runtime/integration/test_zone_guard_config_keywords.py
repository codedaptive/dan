# codechi:test zit
import pytest

from zone_guard_config_seats import check_config_write, config_seat


@pytest.mark.parametrize("seat,command,refused", [
    *[
        pytest.param(seat, "frob 'if true; then git config --global k v; fi'",
                     "git config write outside the clone", id=f"if-{seat}")
        for seat in ("orc", "kong", "designer", "docs", "docs-review", "nagatha",
                     "zoned", "walled", "packages-lane", "orc-only")
    ],
    *[
        pytest.param(seat, "ssh host 'if true; then git config --global k v; fi'",
                     ("git config write outside the clone",), id=f"ssh-if-{seat}")
        for seat in ("orc", "kong", "designer", "docs", "docs-review", "nagatha", "packages-lane")
    ],
    *[
        pytest.param(seat, "frob 'while true; do git config --global k v; done'",
                     "git config write outside the clone", id=f"while-{seat}")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param(seat,
                     "frob 'if true; then GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager "
                     "GIT_CONFIG_VALUE_0=x git log; fi'",
                     "GIT_CONFIG_KEY_0=core.pager", id=f"config-pair-{seat}")
        for seat in ("kong", "docs", "docs-review")
    ],
])
def test_keyword_led_git_config_write(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)


@pytest.mark.parametrize("seat", ["kong", "docs", "docs-review"])
def test_keyword_led_unreadable_export_names_program(tmp_path, seat):
    setup = config_seat(tmp_path, seat)
    command = "frob 'export $N=v; if true; then make build; fi'"
    check_config_write(setup, command, "`true`")
    with pytest.raises(AssertionError):
        check_config_write(setup, command, "`if` after")


@pytest.mark.parametrize("seat", ["orc", "kong"])
def test_keyword_led_git_status_allowed(tmp_path, seat):
    check_config_write(config_seat(tmp_path, seat), "frob 'if true; then git status; fi'", False)

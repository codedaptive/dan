# codechi:test zit
import shlex

import pytest

from zone_guard_config_seats import check_config_write, config_seat


@pytest.mark.parametrize("seat,command,xdg,refused", [
    *(pytest.param(seat, "echo x > ~/.gitconfig", False, True, id=f"home-redirect-{seat}")
      for seat in ("orc", "kong", "designer", "docs", "docs-review", "nagatha",
                   "zoned", "walled", "packages-lane", "orc-only")),
    pytest.param("kong", "echo x >> ~/.gitconfig", False, True, id="home-append-kong"),
    pytest.param("walled", "tee ~/.gitconfig", False, True, id="home-tee-walled"),
    pytest.param("docs", "tee -a ~/.gitconfig", False, True, id="home-tee-append-docs"),
    pytest.param("zoned", "echo x > ~/.config/git/config", False, True, id="default-redirect-zoned"),
    pytest.param("orc", "echo x >> ~/.config/git/config", False, True, id="default-append-orc"),
    pytest.param("kong", "tee ~/.config/git/config", False, True, id="default-tee-kong"),
    pytest.param("walled", "tee -a ~/.config/git/config", False, True, id="default-tee-append-walled"),
    pytest.param("orc", "echo x > {xdg}/git/config", True, True, id="xdg-redirect-literal-orc"),
    pytest.param("kong", "echo x >> {xdg}/git/config", True, True, id="xdg-append-literal-kong"),
    pytest.param("walled", "tee {xdg}/git/config", True, True, id="xdg-tee-literal-walled"),
    pytest.param("docs", "tee -a {xdg}/git/config", True, True, id="xdg-tee-append-literal-docs"),
    pytest.param("orc", "echo x > ~/.GITCONFIG", False, True, id="home-casefold-orc"),
    pytest.param("kong", 'echo x > "$HOME/.gitconfig"', False, True, id="home-variable-kong"),
    pytest.param("walled", "echo x > ~/.config/../.gitconfig", False, True, id="home-resolved-walled"),
    *(pytest.param(seat, "echo x > $XDG_CONFIG_HOME/git/config", True, True, id=f"xdg-variable-set-{seat}")
      for seat in ("orc", "kong")),
    *(pytest.param(seat, "echo x > $XDG_CONFIG_HOME/git/config", False, True, id=f"xdg-variable-unset-{seat}")
      for seat in ("orc", "kong")),
    *(pytest.param(seat, command, False, True, id=f"unknown-cd-{form}-{seat}")
      for seat in ("orc", "kong")
      for form, command in (("redirect", 'cd "$X" && echo x > ~/.gitconfig'),
                            ("tee", 'cd "$X" && tee ~/.config/git/config'))),
    pytest.param("orc", "echo x > $XDG_CONFIG_HOME/app/log", False, True, id="xdg-variable-unset-other-file-orc"),
    pytest.param("orc", 'cd "$X" && echo x > ./.gitconfig', False, False, id="control-unknown-cd-gitconfig-orc"),
    pytest.param("walled", "echo x > ./.gitconfig", False, False, id="control-clone-gitconfig"),
    pytest.param("walled", "echo x > git/config", False, False, id="control-clone-git-config"),
    pytest.param("walled", "cat ~/.gitconfig > out.txt", False, False, id="control-read-global"),
    pytest.param("orc", "echo x > /tmp/x", False, False, id="control-tmp-orc"),
    pytest.param("kong", "echo x > /tmp/x", False, False, id="control-tmp-kong"),
])
def test_gitconfig_redirect(tmp_path, seat, command, xdg, refused):
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    ctx = setup[0]
    ctx.ports.files.ensure_folder(home / ".config")
    if xdg:
        ctx.env["XDG_CONFIG_HOME"] = str(tmp_path / "custom-config")
        command = command.replace("{xdg}", shlex.quote(ctx.env["XDG_CONFIG_HOME"]))
    check_config_write(setup, command, "global git config file" if refused else False)
    if refused:
        with pytest.raises(AssertionError):
            check_config_write(setup, command, "git config write outside the clone")

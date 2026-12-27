# codechi:test zit
import importlib
import shlex
from pathlib import Path

import pytest

from zone_guard_config_seats import check_config_write, config_seat


SEATS = ("orc", "kong", "designer", "docs", "docs-review", "nagatha",
         "zoned", "walled", "packages-lane", "orc-only")


@pytest.mark.parametrize("seat,command", [
    pytest.param(seat, command, id=f"{verb}-{seat}")
    for seat in SEATS
    for verb, command in (
        ("cp", "cp a.txt ~/.gitconfig"),
        ("mv-destination", "mv a.txt ~/.gitconfig"),
        ("mv-source", "mv ~/.gitconfig a.txt"),
        ("ln", "ln -sf a.txt ~/.gitconfig"),
        ("install", "install a.txt ~/.config/git/config"),
        ("rsync", "rsync a.txt ~/.gitconfig"),
        ("sed", "sed -i s/a/b/ ~/.gitconfig"),
        ("perl", "perl -pi -e 1 ~/.gitconfig"),
        ("dd", "dd if=a.txt of=~/.gitconfig"),
        ("awk", "awk 'BEGIN{print \"x\" > \"{home}/.gitconfig\"}'"),
        ("rm", "rm ~/.gitconfig"),
    )
])
def test_gitconfig_tool_writes(tmp_path, seat, command):
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    files = setup[0].ports.files
    files.ensure_folder(home / ".config" / "git")
    files.write_text(Path(setup[1]) / "a.txt", "x\n")
    check_config_write(setup, command.replace("{home}", str(home)), "global git config file")


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param(seat, command, refused, id=f"{case}-{seat}")
    for seat in ("orc", "kong")
    for case, command, refused in (
        ("home-landing", "cp .gitconfig ~/", True),
        ("default-landing", "cp config ~/.config/git/", True),
        ("other-landing", "cp a.txt ~/", False),
        ("read-copy", "cp ~/.gitconfig a.txt", False),
    )
])
def test_gitconfig_copy_landing_and_read(tmp_path, seat, command, refused):
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    files = setup[0].ports.files
    files.ensure_folder(home / ".config" / "git")
    for name in (".gitconfig", "config", "a.txt"):
        files.write_text(Path(setup[1]) / name, "x\n")
    files.write_text(home / ".gitconfig", "x\n")
    check_config_write(setup, command, "global git config file" if refused else False)


@pytest.mark.parametrize("seat,command,refused", [
    *(pytest.param(seat, command, True, id=f"{case}-{seat}")
      for seat in ("orc", "walled")
      for case, command in (("system-redirect", "echo x > /etc/gitconfig"),
                            ("homebrew-tee", "tee /opt/homebrew/etc/gitconfig"))),
    *(pytest.param(seat, command, refused, id=f"{case}-{seat}")
      for seat in ("orc", "kong")
      for case, command, refused in (("global-pointer", "echo x > {tmp}/gg", True),
                                     ("system-pointer", "cp a.txt {tmp}/gs", True),
                                     ("other-file", "echo x > {tmp}/other", False))),
])
def test_gitconfig_system_and_pointers(tmp_path, seat, command, refused):
    setup = config_seat(tmp_path, seat, home=tmp_path / "home")
    setup[0].env.update(GIT_CONFIG_GLOBAL=str(tmp_path / "gg"), GIT_CONFIG_SYSTEM=str(tmp_path / "gs"))
    setup[0].ports.files.write_text(Path(setup[1]) / "a.txt", "x\n")
    check_config_write(setup, command.replace("{tmp}", shlex.quote(str(tmp_path))),
                       "global git config file" if refused else False)


@pytest.mark.parametrize("seat,command", [
    pytest.param(seat, command, id=f"{case}-{seat}")
    for seat in ("orc", "kong", "packages-lane")
    for case, command in (("assigned-variable", "F=~/.gitconfig; echo x > $F"),
                          ("unknown-redirect", "echo x > $F"),
                          ("unknown-copy", "cp a.txt $DEST"))
])
def test_gitconfig_unknown_target(tmp_path, seat, command):
    setup = config_seat(tmp_path, seat, home=tmp_path / "home")
    setup[0].ports.files.write_text(Path(setup[1]) / "a.txt", "x\n")
    check_config_write(setup, command, "git config")


@pytest.mark.parametrize("seat", ["orc", "kong"])
def test_gitconfig_capped_pattern(tmp_path, monkeypatch, seat):
    monkeypatch.setattr(importlib.import_module("dan.hooks.words.glob_matches"), "GLOB_CAP", 1)
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    files = setup[0].ports.files
    for folder in ("a", "b", "git"):
        path = home / ".config" / folder
        files.ensure_folder(path)
        files.write_text(path / "config", "x\n")
    check_config_write(setup, "tee ~/.config/**/config", "git config")

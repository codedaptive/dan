# codechi:test zit
import importlib
import shlex
from pathlib import Path

import pytest

from zone_guard_config_seats import check_config_write, config_seat


SEATS = ("orc", "kong", "designer", "docs", "docs-review", "nagatha",
         "zoned", "walled", "packages-lane", "orc-only")


@pytest.mark.parametrize("seat,command,target,real_target", [
    pytest.param(seat, command, target, real_target, id=f"{verb}-{place}-{seat}")
    for seat in SEATS
    for place, target, real_target in (
        ("home", "~/.gitconfig", "home/.gitconfig"),
        ("default", "~/.config/git/config", "home/.config/git/config"),
        ("xdg", "$XDG_CONFIG_HOME/git/config", "home/xdg/git/config"),
    )
    for verb, command in (
        ("cp", "cp a.txt {target}"),
        ("mv-destination", "mv a.txt {target}"),
        ("mv-source", "mv {target} a.txt"),
        ("ln", "ln -sf a.txt {target}"),
        ("install", "install a.txt {target}"),
        ("rsync", "rsync a.txt {target}"),
        ("sed", "sed -i s/a/b/ {target}"),
        ("perl", "perl -pi -e 1 {target}"),
        ("dd", "dd if=a.txt of={target}"),
        ("awk", "awk 'BEGIN{print \"x\" > \"{real_target}\"}'"),
        ("rm", "rm {target}"),
    )
])
def test_gitconfig_tool_writes(tmp_path, seat, command, target, real_target):
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    setup[0].env["XDG_CONFIG_HOME"] = str(home / "xdg")
    files = setup[0].ports.files
    files.ensure_folder((tmp_path / real_target).parent)
    files.write_text(tmp_path / real_target, "x\n")
    files.write_text(Path(setup[1]) / "a.txt", "x\n")
    command = command.replace("{target}", target).replace("{real_target}", str(tmp_path / real_target))
    lane_reads_no_variable = (target.startswith("$") and seat in ("zoned", "walled", "orc-only")
                              and not command.startswith(("dd ", "awk ")))
    check_config_write(setup, command, ("cannot read this word",) if lane_reads_no_variable else "global git config file")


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


@pytest.mark.parametrize("seat,command,source,refused", [
    pytest.param(seat, command, source, refused, id=f"{case}-{seat}")
    for seat in ("orc", "kong")
    for case, command, source, refused in (
        ("rm-git-folder", "rm -r ~/.config/git", None, True),
        ("rmdir-git-folder", "rmdir ~/.config/git", None, True),
        ("rm-config-folder", "rm -rf ~/.config", None, True),
        ("mv-git-folder", "mv ~/.config/git x", None, True),
        ("copy-git-folder", "cp -r backup/git ~/.config/", "backup/git/config", True),
        ("copy-dot-gitconfig", "cp -r src/. ~/", "src/.gitconfig", True),
        ("rsync-config", "rsync -a x/ ~/.config/git/", "x/config", True),
        ("copy-dot-other", "cp -r src/. ~/", "src/a.txt", False),
        ("rsync-other", "rsync -a y/ ~/.config/git/", "y/notes.txt", False),
        ("rm-tmp", "rm -rf /tmp/x", None, False),
        ("copy-other", "cp a.txt ~/", None, False),
    )
])
def test_gitconfig_folder_operations(tmp_path, seat, command, source, refused):
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    files = setup[0].ports.files
    files.ensure_folder(home / ".config" / "git")
    files.write_text(home / ".gitconfig", "x\n")
    files.write_text(home / ".config" / "git" / "config", "x\n")
    files.write_text(Path(setup[1]) / "a.txt", "x\n")
    if source:
        path = Path(setup[1]) / source
        files.ensure_folder(path.parent)
        files.write_text(path, "x\n")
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
    check_config_write(setup, command, "cannot rule out a global git config file")


@pytest.mark.parametrize("seat,command", [
    pytest.param(seat, command, id=f"{case}-{seat}")
    for seat in ("orc", "kong")
    for case, command in (("tee", "tee ~/.config/**/config"),
                          ("rm", "rm ~/.config/**/config"))
])
def test_gitconfig_capped_pattern(tmp_path, monkeypatch, seat, command):
    monkeypatch.setattr(importlib.import_module("dan.hooks.words.glob_matches"), "GLOB_CAP", 1)
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    files = setup[0].ports.files
    for folder in ("a", "b", "git"):
        path = home / ".config" / folder
        files.ensure_folder(path)
        files.write_text(path / "config", "x\n")
    check_config_write(setup, command, "cannot rule out a global git config file")

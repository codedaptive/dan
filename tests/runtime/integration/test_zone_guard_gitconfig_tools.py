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
    expected = ("cannot read this word",) if lane_reads_no_variable else (
        "global git config file" if "$" in target else "no seat may write it")
    check_config_write(setup, command, expected)


@pytest.mark.parametrize("seat,command,refused", [
    *(pytest.param(seat, command, refused, id=f"{case}-{seat}")
      for seat in ("orc", "kong")
      for case, command, refused in (
          ("home-landing", "cp .gitconfig ~/", "no seat may write it"),
          ("default-landing", "cp config ~/.config/git/", "no seat may write it"),
          ("other-landing", "cp a.txt ~/", False),
          ("read-copy", "cp ~/.gitconfig a.txt", False),
          ("53-unknown-config-landing", 'cp config "$DIR/git/"', "cannot rule out a global git config file"),
          ("53-unknown-other-landing", 'cp a.txt "$DIR/git/"', False),
          ("58-ln-symlink", "ln -s ~/.gitconfig x", "no seat may write it"),
          ("58-ln-hardlink", "ln ~/.gitconfig x", "no seat may write it"),
          ("58-cp-symlink", "cp -s ~/.gitconfig x", "no seat may write it"),
          ("hardlink-cp-short", "cp -l ~/.gitconfig x", "no seat may write it"),
          ("hardlink-cp-long", "cp --link ~/.gitconfig x", "no seat may write it"),
          ("hardlink-cp-prefix", "cp --li ~/.gitconfig x", "no seat may write it"),
          ("hardlink-cp-local", "cp -l a.txt x", False),
          ("58-link", "link ~/.gitconfig x", "no seat may write it"),
          ("58-local-link", "ln -s a.txt x", False),
          ("59-sudoedit", "sudoedit ~/.gitconfig", "no seat may write it"),
          ("61-curl-short", "curl -o ~/.gitconfig https://x", "no seat may write it"),
          ("61-curl-long", "curl --output ~/.gitconfig https://x", "no seat may write it"),
          ("61-wget-short", "wget -O ~/.gitconfig https://x", "no seat may write it"),
          ("61-wget-long", "wget --output-document ~/.gitconfig https://x", "no seat may write it"),
          ("61-tar-short", "tar -xf a.tar -C ~/.config/git", "no seat may write it"),
          ("61-tar-long", "tar -x -f a.tar --directory ~/.config/git", "no seat may write it"),
          ("61-unzip", "unzip a.zip -d ~/.config/git", "no seat may write it"),
          ("bsdtar-dest", "bsdtar -xf a.tar -C ~/.config/git", "no seat may write it"),
          ("gtar-dest", "gtar -x -f a.tar --directory ~/.config/git", "no seat may write it"),
          ("bsdtar-absolute", "/usr/bin/bsdtar -xf a.tar -C ~/.config/git", "no seat may write it"),
          ("bsdtar-local", "bsdtar -xf a.tar -C out", False),
          ("tar-cwd-home", "cd ~ && tar -xf a.tar", "no seat may write it"),
          ("unzip-cwd-home", "cd ~ && unzip a.zip", "no seat may write it"),
          ("tar-dest-home", "tar -xf a.tar -C ~", "no seat may write it"),
          ("tar-cwd-project", "cd ~/devlop/project && tar -xf a.tar", False),
          ("unzip-cwd-project", "cd ~/devlop/project && unzip a.zip", False),
          ("61-sponge", "sponge ~/.gitconfig", "no seat may write it"),
          ("61-scp-download", "scp host:x ~/.gitconfig", "no seat may write it"),
          ("61-split", "split -a 1 -b 1 a.txt ~/.gitconfi", "no seat may write it"),
          ("split-default-suffix", "split -b 1 a.txt ~/.gitconf", "no seat may write it"),
          ("split-glued-suffix", "split -a1 a.txt ~/.config/git/confi", "no seat may write it"),
          ("split-long-suffix-local", "split -a 3 a.txt ~/.gitconfi", False),
          ("curl-output-dir", "curl --output-dir ~/.config/git -O https://h/config", "no seat may write it"),
          ("curl-cwd-home", "cd ~ && curl -O https://h/.gitconfig", "no seat may write it"),
          ("curl-header-home", "cd ~ && curl -J -O https://h/x", "no seat may write it"),
          ("wget-prefix-home", "wget -P ~ https://h/.gitconfig", "no seat may write it"),
          ("wget-prefix-git", "wget --directory-prefix=~/.config/git https://h/config", "no seat may write it"),
          ("wget-cwd-home", "cd ~ && wget https://h/.gitconfig", "no seat may write it"),
          ("curl-output-dir-local", "curl --output-dir out -O https://h/config", False),
          ("curl-output-dir-short-output", "curl --output-dir ~/.config/git -o config https://h/x", "no seat may write it"),
          ("curl-output-dir-short-output-local", "curl --output-dir out -o config https://h/x", False),
          ("curl-config-no-url", "cd ~ && curl -O -K cfg.txt", "cannot rule out a global git config file"),
          ("curl-config-project", "cd ~/devlop/project && curl -O -K cfg.txt https://h/x",
           "cannot rule out a global git config file"),
          ("wget-execute-output", "wget -O out.txt -e output_document=~/.gitconfig https://h/x",
           "cannot rule out a global git config file"),
          ("curl-url-equals", "cd ~ && curl -O --url=https://h/x", "no seat may write it"),
          ("wget-input-home", "wget -P ~ -i urls.txt", "no seat may write it"),
          ("wget-input-local", "wget -P out -i urls.txt", False),
          ("wget-percent-basename", "wget -P ~ https://h/%2Egitconfig", "no seat may write it"),
          ("wget-content-disposition-home", "wget --content-disposition -P ~ https://h/x", "no seat may write it"),
          ("wget-content-disposition-local", "wget --content-disposition -P out https://h/x", False),
          ("split-unknown-suffix", 'split -a "$N" -b 1 a.txt ~/.gitconfi', "no seat may write it"),
          ("gsplit", "gsplit -a 1 -b 1 a.txt ~/.gitconfi", "no seat may write it"),
          ("unlzma", "unlzma ~/.gitconfig.lzma", "no seat may write it"),
          ("lzma-decompress", "lzma -d ~/.gitconfig.lzma", "no seat may write it"),
          ("unlz4", "unlz4 ~/.gitconfig.lz4", "no seat may write it"),
          ("lz4-decompress", "lz4 -d ~/.gitconfig.lz4", "no seat may write it"),
          ("unpigz", "unpigz ~/.gitconfig.gz", "no seat may write it"),
          ("pigz-decompress", "pigz -d ~/.gitconfig.gz", "no seat may write it"),
          ("unlzma-local", "unlzma a.txt.lzma", False),
          ("curl-unplaced-plain", 'curl -o "$OUT/x/out.txt" https://h/x', False),
          ("curl-unplaced-output-dir", 'curl --output-dir "$OUT/x" -O https://h/config', "cannot rule out a global git config file"),
          ("wget-prefix-local", "wget -P out https://h/config", False),
          ("curl-header-project", "cd ~/devlop/project && curl -J -O https://h/x", False),
          ("gunzip", "gunzip ~/.gitconfig.gz", "no seat may write it"),
          ("gzip-decompress", "gzip -d ~/.gitconfig.gz", "no seat may write it"),
          ("bunzip2", "bunzip2 ~/.gitconfig.bz2", "no seat may write it"),
          ("xz-decompress", "xz -d ~/.gitconfig.xz", "no seat may write it"),
          ("unxz", "unxz ~/.gitconfig.xz", "no seat may write it"),
          ("zstd-decompress", "zstd -d ~/.gitconfig.zst", "no seat may write it"),
          ("zstd-output", "zstd -d a.zst -o ~/.gitconfig", "no seat may write it"),
          ("gzip-input", "gzip ~/.gitconfig", "no seat may write it"),
          ("xz-input", "xz ~/.gitconfig", "no seat may write it"),
          ("gunzip-local", "gunzip a.txt.gz", False),
          ("gzip-keep", "gzip -k ~/.gitconfig", False),
          ("gzip-stdout", "gzip -c ~/.gitconfig", False),
          ("61-curl-local", "curl -o out.txt https://x", False),
          ("61-tar-local", "tar -xf a.tar -C out", False),
          ("61-unzip-local", "unzip a.zip -d out", False),
          ("61-scp-upload", "scp ~/.gitconfig host:x", False),
          ("61-split-local", "split a.txt part-", False),
          ("61-scp-folder-config", "scp host:config ~/.config/git/", "no seat may write it"),
          ("61-scp-home-dotfile", "scp host:.gitconfig ~/", "no seat may write it"),
          ("61-scp-folder-other", "scp host:a.txt ~/.config/git/", False),
          ("61-scp-recursive-git", "scp -r host:git ~/.config/", "no seat may write it"),
          ("61-scp-recursive-config", "scp -r host:.config ~/", "no seat may write it"),
          ("61-scp-recursive-other", "scp -r host:notes ~/x/", False),
      )),
    *(pytest.param(seat, command, refused, id=f"{case}-{seat}")
      for seat in ("orc", "kong", "designer")
      for case, command, refused in (
          ("52-parallel-cp", "parallel sh -c 'cp a.txt ~/.gitconfig'", "no seat may write it"),
          ("52-parallel-dd", "parallel bash -c 'dd if=a.txt of={home}/.gitconfig'", "no seat may write it"),
          ("52-parallel-redirect", "parallel sh -c 'echo x > ~/.gitconfig'", "no seat may write it"),
          ("52-parallel-local", "parallel sh -c 'cp a.txt b.txt'", False),
      )),
    *(pytest.param("designer", command, refused, id=f"{case}-designer")
      for case, command, refused in (
          ("59-sudoedit", "sudoedit ~/.gitconfig", "no seat may write it"),
          ("59-patch", "patch ~/.gitconfig fix.diff", "no seat may write it"),
          ("59-patch-input", "patch -i fix.diff ~/.gitconfig", "no seat may write it"),
          ("59-patch-local", "patch -i fix.diff a.txt", False),
          ("patch-dir-home", "patch -d ~ -p1 -i fix.diff", "no seat may write it"),
          ("patch-cwd-home", "cd ~ && patch -p1 -i fix.diff", "no seat may write it"),
          ("patch-cwd-project", "cd ~/devlop/project && patch -p1 -i fix.diff", False),
      )),
    *(pytest.param(seat, command, refused, id=f"{case}-{seat}")
      for seat in ("orc", "kong", "walled")
      for case, command, refused in (
          ("62-touch-reference", "touch -r ~/.gitconfig a.txt", False),
          ("62-truncate-reference", "truncate -r ~/.gitconfig a.txt", False),
          ("62-touch-target", "touch -r a.txt ~/.gitconfig", "no seat may write it"),
      )),
])
def test_gitconfig_copy_landing_and_read(tmp_path, seat, command, refused):
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    files = setup[0].ports.files
    files.ensure_folder(home / ".config" / "git")
    files.ensure_folder(home / "devlop" / "project")
    files.ensure_folder(Path(setup[1]) / "out")
    for folder in (Path(setup[1]), home, home / "devlop" / "project"):
        files.write_text(folder / "fix.diff", "x\n")
    for folder in (Path(setup[1]), home):
        for name in ("cfg.txt", "urls.txt"):
            files.write_text(folder / name, "x\n")
    for name in (".gitconfig", "config", "a.txt", "a.txt.lzma"):
        files.write_text(Path(setup[1]) / name, "x\n")
    for name in (".gitconfig.lzma", ".gitconfig.lz4", ".gitconfig.gz"):
        files.write_text(home / name, "x\n")
    files.write_text(home / ".gitconfig", "x\n")
    files.write_text(home / ".config" / "git" / "config", "x\n")
    check_config_write(setup, command.replace("{home}", str(home)), refused)


@pytest.mark.parametrize("seat,pointer,command,refused", [
    pytest.param(seat, pointer, command, refused, id=f"54-{case}-{pointer}-{seat}")
    for seat in ("orc", "kong", "walled")
    for pointer in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")
    for case, command, refused in (
        ("null", "echo x > /dev/null", False),
        ("home-control", "echo x > ~/.gitconfig", "no seat may write it"),
    )
])
def test_gitconfig_null_pointer(tmp_path, seat, pointer, command, refused):
    home = tmp_path / "home"
    setup = config_seat(tmp_path, seat, home=home)
    setup[0].env[pointer] = "/dev/null"
    files = setup[0].ports.files
    files.ensure_folder(home / ".config" / "git")
    files.write_text(home / ".gitconfig", "x\n")
    files.write_text(home / ".config" / "git" / "config", "x\n")
    files.write_text(Path(setup[1]) / "a.txt", "x\n")
    check_config_write(setup, command, refused)


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param(seat, command, refused, id=f"60-{case}-{seat}")
    for seat in ("orc", "kong")
    for case, command, refused in (
        ("pnpm-copy", "pnpm exec cp a.txt ~/.gitconfig", "no seat may write it"),
        ("yarn-remove", "yarn exec rm ~/.gitconfig", "no seat may write it"),
        ("pnpm-local", "pnpm exec cp a.txt b.txt", False),
        ("pnpm-shell", "pnpm exec sh -c 'cp a.txt ~/.gitconfig'", "no seat may write it"),
        ("pnpm-env", "pnpm exec env cp a.txt ~/.gitconfig", "no seat may write it"),
        ("npm-exec", "npm exec -- cp a.txt ~/.gitconfig", "no seat may write it"),
        ("npx-copy", "npx cp a.txt ~/.gitconfig", "no seat may write it"),
        ("pnpx-copy", "pnpx cp a.txt ~/.gitconfig", "no seat may write it"),
        ("bunx-copy", "bunx cp a.txt ~/.gitconfig", "no seat may write it"),
        ("bun-x", "bun x cp a.txt ~/.gitconfig", "no seat may write it"),
        ("npx-command", "npx -c 'cp a.txt ~/.gitconfig'", "no seat may write it"),
        ("npx-local", "npx cp a.txt b.txt", False),
        ("pnpm-shell-local", "pnpm exec sh -c 'cp a.txt b.txt'", False),
    )
])
def test_gitconfig_package_exec(tmp_path, seat, command, refused):
    home = tmp_path / "home"
    ctx, _, packages_only = config_seat(tmp_path, seat, home=home)
    cwd = home / "devlop" / "project"
    files = ctx.ports.files
    files.ensure_folder(cwd / ".git")
    files.ensure_folder(home / ".config" / "git")
    files.write_text(cwd / "package.json", "{}\n")
    files.write_text(cwd / "a.txt", "x\n")
    files.write_text(home / ".gitconfig", "x\n")
    files.write_text(home / ".config" / "git" / "config", "x\n")
    check_config_write((ctx, str(cwd), packages_only), command, refused)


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
        ("53-unplaced-folder-config", 'cp -r backup/git "$DIR/.config/"', "backup/git/config", True),
        ("53-unplaced-folder-other", 'cp -r backup/notes "$DIR/x/"', "backup/notes/a.txt", False),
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

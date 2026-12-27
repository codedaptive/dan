# codechi:test zit
import pytest

from zone_guard_config_seats import REMOTE, check_config_write, config_seat


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("kong", "echo 'git config --global x.y z' | parallel --pipe 'sh -s \"a\nb\"' ::: a",
                 REMOTE, id="kong-stdin-shell-quoted-newline"),
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", True, id=f"{seat}-fed-{n}")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
        for n, form in enumerate((
            "sudo -s", "sudo -i", "doas -s", "sudo -s --", "env sudo -s",
            "env -S 'sudo -s'", "env -S 'sudo -i'",
        ), 1)
    ],
    *[
        pytest.param(seat, "sudo -s <<< 'git config --global x.y z'", True, id=f"{seat}-here-string")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
    ],
    *[
        pytest.param(seat, form, False, id=f"{seat}-stdin-control-{n}")
        for seat in ("orc", "kong")
        for n, form in enumerate((
            "xargs -I{} echo {}", "env -S 'git status'", "xargs sh -c 'git status'",
            "xargs -I{} sudo -s", "sudo -s",
        ), 1)
    ],
    *[
        pytest.param(seat, "echo x | xargs -I{} sudo -s", False, id=f"{seat}-xargs-stdin-dev-null-sudo")
        for seat in ("orc", "kong", "zoned")
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", token,
                     id=f"{seat}-xargs-stdin-{name}")
        for seat, token in (("orc", True), ("kong", True), ("zoned", REMOTE))
        for name, form in (
            ("open-tty-short", "xargs -o sh -s"),
            ("open-tty-long", "xargs --open-tty sh -s"),
            ("open-tty-combined", "xargs -oI{} sh -s"),
            ("open-tty-placeholder", "xargs -o -I{} sudo -s"),
            ("plain", "xargs sh -s"),
            ("unknown-option", "xargs --frob sh -s"),
        )
        if (seat, name) != ("zoned", "unknown-option")
    ],
    pytest.param("zoned", "echo 'git config --global x.y z' | xargs --frob sh -s", "command word `$RUNNER_COMMAND`",
                 id="zoned-xargs-stdin-unknown-option"),
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", True, id=f"{seat}-stdin-pin-{n}")
        for seat in ("orc", "kong", "packages-lane")
        for n, form in enumerate(("env -S 'sh'", "xargs -I{} sh -c '{}'"), 1)
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | parallel --pipe {form} -s", True,
                     id=f"{seat}-parallel-pipe-{form}")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
        for form in ("sudo", "doas")
    ],
    *[
        pytest.param(seat, "S=sudo; echo 'git config --global x.y z' | $S -s", True,
                     id=f"{seat}-variable-sudo-stdin")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"{seat}-one-rule-pipe-{name}")
        for seat in ("zoned", "walled")
        for name, form in (
            ("sudo-s", "sudo -s"), ("sudo-i", "sudo -i"), ("doas-s", "doas -s"),
            ("env-sudo", "env -S 'sudo -s'"), ("parallel-sudo", "parallel --pipe sudo -s"),
            ("busybox", "busybox sh -s"), ("ssh", "ssh host sh -s"),
        )
    ],
    *[
        pytest.param(seat, f"{form} < script.sh", True, id=f"{seat}-one-rule-file-{name}")
        for seat in ("zoned", "walled")
        for name, form in (("sudo", "sudo -s"), ("busybox", "busybox sh -s"))
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-one-rule-remote-{name}")
        for seat in ("zoned", "walled", "orc", "kong", "designer", "docs", "packages-lane")
        for name, command in (("file", REMOTE), ("cat", "cat script.sh | ssh host sh -s"))
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | ssh host sh -s", REMOTE,
                     id=f"{seat}-one-rule-pipe-ssh")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | sudo -s", REMOTE,
                     id=f"{seat}-one-rule-pipe-sudo-s")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | parallel --pipe {form} ::: a", REMOTE,
                     id=f"{seat}-rewritten-runner-{name}")
        for seat in ("orc", "kong")
        for name, form in (("bare", "$SHELL -s"), ("quoted", '"$SHELL" -s'), ("single", "'$SHELL -s'"))
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-rewritten-control-{name}")
        for seat in ("orc", "kong")
        for name, command in (("python", "echo x | python3 t.py $F"),
                              ("cat", "echo x | parallel --pipe cat ::: $HOME"))
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | parallel --pipe sh ::: {arg}", REMOTE,
                     id=f"{seat}-parallel-item-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, arg in (("stdin-option", "-s"), ("stdin-dash", "-"))
    ],
    *[
        pytest.param(seat, "echo x | parallel --pipe sh ::: x", False, id=f"{seat}-parallel-item-control")
        for seat in ("zoned", "orc", "kong")
    ],
    *[
        pytest.param(seat, command, REMOTE, id=f"{seat}-remote-nonfile-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, command in (("stdin", "ssh host sh -s < /dev/stdin"),
                              ("cat-stdin", "echo 'git config --global x.y z' | cat /dev/stdin | ssh host sh -s"),
                              ("missing", "ssh host sh -s < nofile.sh"))
    ],
    *[
        pytest.param(seat, command, REMOTE, id=f"{seat}-ssh-option-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, command in (("local", "echo 'git config --global x.y z' | ssh -o 'LocalCommand=sh -s' -o PermitLocalCommand=yes host true"),
                              ("proxy", "ssh -o 'ProxyCommand=sh -s' host true < script.sh"),
                              ("known-hosts", "echo x | ssh -oKnownHostsCommand=sh host true"),
                              ("after-host", "echo x | ssh host -o 'ProxyCommand=sh -s' true"))
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-ssh-option-control-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, command in (("batch", "ssh -o BatchMode=yes host sh -s < script.sh"),)
    ],
    *[
        pytest.param(seat, command, "ssh -F file", id=f"{seat}-ssh-unfed-{name}")
        for seat in ("zoned", "orc", "kong", "docs")
        for name, command in (("config-file", "ssh -F cfg host true"),
                              ("include", "ssh -o Include=cfg host true"),
                              ("include-attached", "ssh -oInclude=cfg host true"),
                              ("proxy-sh", "ssh -o ProxyCommand=sh host true"),
                              ("local-sh", "ssh -o LocalCommand=sh host true"),
                              ("proxy-nc", "ssh -o 'ProxyCommand=nc %h %p' host true"))
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-ssh-unfed-control-{name}")
        for seat in ("zoned", "orc", "kong", "docs")
        for name, command in (("plain", "ssh host true"), ("bare", "ssh host"),
                              ("port", "ssh -p 22 host true"),
                              ("strict", "ssh -o StrictHostKeyChecking=no host true"),
                              ("jump", "ssh -o ProxyJump=bastion host true"))
    ],
    *[
        pytest.param(seat, command, refused, id=f"{seat}-ssh-unfed-parallel-{name}")
        for seat in ("zoned", "orc", "kong", "docs")
        for name, command, refused in (("bare", "parallel ssh -F cfg host true ::: a", True),
                                       ("quoted", 'parallel "ssh -F cfg host true" ::: a', True),
                                       ("control", "parallel ssh host true ::: a", False))
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | parallel --pipe $(which sh) -s ::: a", token,
                     id=f"{seat}-substitution-stdin-pin")
        for seat, token in (("zoned", "is rewritten by the shell"), ("orc", True))
    ],
    *[
        pytest.param(seat, "bash -s < script.sh", REMOTE, id=f"{seat}-file-bash-stdin")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param("zoned", command, False, id=f"zoned-one-rule-control-{name}")
        for name, command in (("ssh", "ssh host sh -s"), ("man", "man bash"), ("sudo", "sudo -s"))
    ],
])
def test_config_write_stdin(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)

# codechi:test zit
import pytest

from zone_guard_config_seats import REMOTE, check_config_write, config_seat


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("zoned", "sem echo x", ("cannot tell what `sem` runs in a lane",), id="setters_sem-zoned-echo"),
    pytest.param("zoned", "sem rm /tmp/outside/tracked", ("cannot tell what `sem` runs in a lane",), id="setters_sem-zoned-outside"),
    pytest.param("orc-only", "sem echo x", ("cannot tell what `sem` runs in a lane",), id="setters_sem-orc-only-echo"),
    pytest.param("orc-only", "sem rm /tmp/outside/tracked", ("cannot tell what `sem` runs in a lane",), id="setters_sem-orc-only-outside"),
    pytest.param("designer", "sem -J p echo x", ("`-J`/`--profile`",), id="setters_sem-designer-profile"),
    pytest.param("designer", "PARALLEL=x sem echo x", ("with `PARALLEL` set",), id="setters_sem-designer-parallel"),
    pytest.param("designer", "HOME=/tmp/x sem echo x", ("with `HOME` set",), id="setters_sem-designer-home"),
    pytest.param("nagatha", "sem -J p echo x", ("`-J`/`--profile`",), id="setters_sem-nagatha-profile"),
    pytest.param("nagatha", "PARALLEL=x sem echo x", ("with `PARALLEL` set",), id="setters_sem-nagatha-parallel"),
    pytest.param("nagatha", "HOME=/tmp/x sem echo x", ("with `HOME` set",), id="setters_sem-nagatha-home"),
    pytest.param("orc", "sem -J p echo x", ("`-J`/`--profile`",), id="setters_sem-orc-profile"),
    pytest.param("orc", "PARALLEL=x sem echo x", ("with `PARALLEL` set",), id="setters_sem-orc-parallel"),
    pytest.param("orc", "HOME=/tmp/x sem echo x", ("with `HOME` set",), id="setters_sem-orc-home"),
    pytest.param("kong", "sem -J p echo x", ("`-J`/`--profile`",), id="setters_sem-kong-profile"),
    pytest.param("kong", "PARALLEL=x sem echo x", ("with `PARALLEL` set",), id="setters_sem-kong-parallel"),
    pytest.param("kong", "HOME=/tmp/x sem echo x", ("with `HOME` set",), id="setters_sem-kong-home"),
    pytest.param("orc", "sem echo x", False, id="setters_sem-orc-echo-control"),
    pytest.param("kong", "frob 'export GIT_CONFIG_GLOBAL=\"a\nb\"; git status'", "GIT_CONFIG_GLOBAL",
                 id="kong-runner-config-quoted-newline"),
    *[
        pytest.param(seat, 'frob "export GIT_CONFIG_GLOBAL=/tmp/g; echo $(git status)"', False,
                     id=f"{seat}-ff26-outer-substitution")
        for seat in ("kong", "zoned")
    ],
    pytest.param("kong", "frob 'export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor "
                 "GIT_CONFIG_VALUE_0=x; export X=$(make build)'",
                 ("`make`", "GIT_CONFIG_KEY_0=core.fsmonitor"), id="kong-ff27-threaded-export"),
    pytest.param("kong", "frob 'export X=$(make build)'", False, id="kong-ff27-no-export-control"),
    *[
        pytest.param(seat, command, refused, id=f"{seat}-process-substitution-{case}")
        for seat in ("orc", "kong")
        for case, command, refused in (
            ("export-input", "export X=<(git -c include.path=f status)", "include.path"),
            ("nested-input", "frob 'export X=<(git -c include.path=f status)'", "include.path"),
            ("export-output", "export X=>(git -c include.path=f status)", "include.path"),
            ("nested-config-write", "frob 'export X=<(git config --global x.y z)'", True),
            ("status-control", "export X=<(git status)", False),
            ("runner-command", "frob 'cat <(git -c include.path=f status)'", "include.path"),
            ("shell-command", "sh -c 'cat <(git -c include.path=f status)'", "include.path"),
            ("runner-command-control", "frob 'cat <(git status)'", False),
        )
    ],
    *[
        pytest.param("kong", f"GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor "
                     f"GIT_CONFIG_VALUE_0=x {runner}", f"`{name}`", id=f"kong-ff17-{name}")
        for name, runner in (("ionice", "ionice -p 1"), ("taskset", "taskset -p 1"))
    ],
    *[
        pytest.param(seat, "frob 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor "
                     "GIT_CONFIG_VALUE_0=x sh script.sh'", "`sh`", id=f"{seat}-ff18-script")
        for seat in ("docs", "kong", "zoned")
    ],
    *[
        pytest.param(seat, f"frob '{setting}; GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor "
                     f"GIT_CONFIG_VALUE_0=x; make build'", "`make`", id=f"{seat}-ff19-{name}")
        for seat, name, setting in (("kong", "set-a", "set -a"), ("zoned", "set-a", "set -a"),
                                    ("kong", "allexport", "set -o allexport"))
    ],
    pytest.param("kong", "frob 'set -a; GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap "
                 "GIT_CONFIG_VALUE_0=!echo; git zap'", "`!` alias", id="kong-ff19-git-alias"),
    pytest.param("kong", "frob 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor "
                 "GIT_CONFIG_VALUE_0=x; make build'", False, id="kong-ff19-no-set-control"),
    pytest.param("kong", "frob 'set -a; set +a; GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor "
                 "GIT_CONFIG_VALUE_0=x; make build'", False, id="kong-ff19-unset-control"),
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"{seat}-round2-shell-{name}")
        for seat in ("orc", "kong")
        for name, form in (
            ("quoted", '"$SHELL" -s foo'),
            ("bare", "$SHELL -s t.sh"),
            ("find", 'find . -exec "$SHELL" -s {} +'),
            ("xargs", 'xargs "$SHELL" -s'),
            ("xargs-replace", 'xargs -I{} "$SHELL" -s {}'),
            ("nested", "sh -c '$SHELL -s foo'"),
        )
    ],
    *[
        pytest.param(seat, 'echo x | xargs "$SHELL"', False, id=f"{seat}-round2-xargs-file-control")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param(seat, command, refused, id=f"{seat}-sh-c-export-{name}")
        for seat in ("kong", "zoned")
        for name, command, refused in (
            ("order", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; sh -c "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("bash", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; bash -c "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("rbash", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; rbash -c "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("timeout", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; timeout 5 sh -c "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("xargs", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; echo a | xargs sh -c "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("env-s", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; env -S "sh -c \'echo $X; git status\'"', "GIT_CONFIG_GLOBAL"),
            ("find-exec", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; find . -exec sh -c "echo $X; git status" \\;', "GIT_CONFIG_GLOBAL"),
            ("flock", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; flock /tmp/l -c "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("script", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; script -qc "echo $X; git status" /dev/null', "GIT_CONFIG_GLOBAL"),
            ("watch", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; watch "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("parallel", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; parallel sh -c "echo $X; git status" ::: a', "GIT_CONFIG_GLOBAL"),
            ("frob", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; frob "echo $X; git status"', "GIT_CONFIG_GLOBAL"),
            ("frob-escaped", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; frob "echo $X; echo \\$(git status)"', "GIT_CONFIG_GLOBAL"),
            ("frob-escaped-backtick", 'X=\'; export GIT_CONFIG_GLOBAL=/tmp/g\'; frob "echo $X; echo \\`git status\\`"', "GIT_CONFIG_GLOBAL"),
            ("frob-escaped-only", 'frob "echo hi; echo \\$(git status)"', "GIT_CONFIG_GLOBAL"),
            ("frob-single-span", "frob 'echo hi; echo $(git status)'", "GIT_CONFIG_GLOBAL"),
            ("frob-single-nested", "echo $(frob 'echo hi; echo $(git status)')", "GIT_CONFIG_GLOBAL"),
            ("frob-outer-control", 'frob "echo hi; echo $(git status)"', False),
            ("parallel-control", 'parallel sh -c "echo hi; git status" ::: a', False),
            ("control", 'sh -c "echo hi; git status"', False),
            ("flock-words-control", 'flock /tmp/l echo "$X"; git status', False),
            ("watch-exec-control", 'watch -x echo "$X"; git status', False),
        )
    ],
    *[
        pytest.param("zoned", f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"zoned-round2-runner-{name}")
        for name, form in (
            ("frob-line", "frob '$SHELL -s'"),
            ("frob-words", 'frob "$SHELL" -s'),
            ("rg-pre", "rg --pre '$SHELL -s' x"),
        )
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-round2-data-{name}")
        for seat in ("orc", "kong", "docs", "zoned")
        for name, command in (
            ("parallel", 'echo x | parallel echo ::: "$SHELL" -s'),
            ("python", "echo x | python3 t.py $F -v"),
        )
    ],
    *[
        pytest.param(seat, 'echo \'git config --global x.y z\' | parallel -j 4 "$SHELL" -s ::: a', REMOTE,
                     id=f"{seat}-round2-parallel-program-safety")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"{seat}-round2-ssh-remote-{name}")
        for seat in ("orc", "kong", "zoned")
        for name, form in (("shell", 'ssh host "$SHELL" -s'), ("bare", 'ssh host "$SHELL"'))
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | parallel '{}' ::: '$SHELL -s'", token,
                     id=f"{seat}-round2-template-item")
        for seat, token in (("orc", True), ("kong", "cannot tell what `parallel` runs"),
                            ("zoned", ("command word `$RUNNER_INPUT`",)))
    ],
    *[
        pytest.param(seat, "export $X=1; parallel echo ::: a",
                     ("so the guard cannot tell which variable it sets",) if seat == "orc-only" else ("inherits `PARALLEL`",),
                     id=f"{seat}-round2-parallel-unread-export")
        for seat in ("designer", "nagatha", "orc-only")
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-round2-{name}")
        for seat in ("orc", "kong", "zoned")
        for name, command in (("ssh-remote-file", 'ssh host "$SHELL" -s < script.sh'),
                              ("bare-script", "echo x | python3 $SCRIPT"))
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"{seat}-target-first-{name}")
        for seat in ("orc", "kong", "docs", "zoned")
        for name, form in (
            ("docker", 'docker exec ctr "$SHELL" -s'),
            ("docker-i", 'docker exec -i ctr "$SHELL" -s'),
            ("podman", 'podman exec ctr "$SHELL" -s'),
            ("kubectl", 'kubectl exec pod -- "$SHELL" -s'),
            ("kubectl-it", 'kubectl exec -it pod -- "$SHELL" -s'),
            ("docker-bare", "docker exec ctr $SHELL -s"),
            ("docker-file", 'docker exec ctr "$SHELL" -s foo'),
            ("docker-valued", 'docker exec -u root -w /x ctr "$SHELL" -s'),
            ("kubectl-valued", 'kubectl exec -n ns pod -c c -- "$SHELL" -s'),
            ("docker-container", 'docker container exec ctr "$SHELL" -s'),
            ("docker-compose", 'docker compose exec svc "$SHELL" -s'),
            ("podman-container", 'podman container exec ctr "$SHELL" -s'),
            ("unlisted-double-dash", 'frob -- host "$SHELL" -s'),
        )
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}",
                     "is rewritten by the shell" if seat == "zoned" and name == "parallel-program" else REMOTE,
                     id=f"{seat}-runner-list-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, form in (
            ("parallel-shell-operand", 'parallel sh "$SHELL" -s ::: a'),
            ("parallel-program", 'parallel "$SHELL" -s ::: a'),
            ("docker-run", 'docker run img "$SHELL" -s'),
            ("docker-run-unknown", 'docker run --noval img chroot ls "$SHELL" -s'),
            ("docker-shell-operand", 'docker exec ctr sh "$SHELL" -s'),
            ("docker-sh-c", "docker exec ctr sh -c '$SHELL -s'"),
            ("docker-env", 'docker exec ctr env "$SHELL" -s'),
        )
    ],
    *[
        pytest.param(seat, f"echo x | {form}", False, id=f"{seat}-runner-list-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, form in (
            ("docker-two-args", 'docker exec ctr a b "$SHELL" -s'),
            ("python-argv", 'python3 t.py "$SHELL" -s'),
            ("docker-a", 'docker exec ctr a "$SHELL" -s'),
            ("docker-echo", 'docker exec ctr echo "$SHELL" -s'),
            ("docker-rewritten-container-ls", 'docker exec "$CTR" ls'),
            ("docker-run-echo", 'docker run img echo "$SHELL" -s'),
            ("kubectl-echo", 'kubectl exec pod -- echo "$SHELL" -s'),
            ("docker-echo-sh", "docker exec ctr echo sh -s"),
            ("docker-printf-sh", "docker exec ctr printf sh -s"),
            ("docker-run-echo-sh", "docker run img echo sh -s"),
            ("kubectl-echo-sh", "kubectl exec pod -- echo sh -s"),
            ("podman-a", 'podman exec ctr a "$SHELL" -s'),
            ("kubectl-a", 'kubectl exec pod -- a "$SHELL" -s'),
            ("parallel-double-dash", 'parallel -- echo "$SHELL" -s ::: a'),
            ("python-container", 'python3 container "$SHELL" -s'),
        )
    ],
    *[
        pytest.param(seat, 'echo x | docker $SUB "$CTR" -s', REMOTE,
                     id=f"{seat}-runner-list-docker-quoted-after-rewrite")
        for seat in ("kong", "docs", "zoned")
    ],
    *[
        pytest.param(seat, 'echo x | docker $SUB exec -e "$SHELL" -s',
                     REMOTE if seat == "zoned" else "runs an alias from git config",
                     id=f"{seat}-runner-list-docker-rewritten-option-value")
        for seat in ("kong", "docs", "zoned")
    ],
    *[
        pytest.param(seat, f"{feed}{command}",
                     "runs an alias from git config" if seat != "zoned" and name.endswith("container") else True,
                     id=f"{seat}-runner-list-rewritten-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, command, feed in (
            ("container", "docker exec $X echo sh -s", "echo x | "),
            ("nested-container", "docker exec $X docker exec ctr echo sh -s", "echo x | "),
            ("option-value", "docker exec -e $E ctr echo sh -s", "echo x | " if seat == "zoned" else ""),
        )
    ],
    *[
        pytest.param(seat, "echo x | docker exec ctr frob git config --global x.y z", True,
                     id=f"{seat}-runner-list-docker-frob-config")
        for seat in ("kong", "docs", "zoned")
    ],
    *[
        pytest.param(seat, "echo x | parallel echo sh -s ::: a", REMOTE,
                     id=f"{seat}-runner-list-parallel-limit")
        for seat in ("kong", "docs", "zoned")
    ],
    *[
        pytest.param(seat, f"echo x | {form}",
                     "is rewritten by the shell" if seat == "zoned" and name == "parallel-pipe" else True,
                     id=f"{seat}-runner-list-lone-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, form in (
            ("docker-i", 'docker exec -i ctr "$SHELL"'),
            ("podman-i", 'podman exec -i ctr "$SHELL"'),
            ("podman-latest", 'podman exec --latest "$SHELL"'),
            ("podman-latest-true", 'podman exec --latest=true "$SHELL" -s'),
            ("podman-run-latest-true", 'podman run --latest=true "$SHELL" -s'),
            ("podman-latest-false", 'podman exec --latest=false ctr "$SHELL" -s'),
            ("podman-l", 'podman exec -l "$SHELL"'),
            ("podman-il", 'podman exec -il "$SHELL"'),
            ("podman-dl", 'podman exec -dl "$SHELL"'),
            ("podman-itl", 'podman exec -itl "$SHELL"'),
            ("podman-run-label", 'podman run -l k=v img "$SHELL"'),
            ("docker-run-publish-all", 'docker run -P img "$SHELL"'),
            ("docker-run-publish-all-long", 'docker run --publish-all img "$SHELL"'),
            ("docker-run-quiet", 'docker run -q img "$SHELL"'),
            ("docker-run-read-only", 'docker run --read-only img "$SHELL"'),
            ("kubectl-i", 'kubectl exec -i pod -- "$SHELL"'),
            ("kubectl-it", 'kubectl exec -it pod -- "$SHELL"'),
            ("parallel-pipe", 'parallel --pipe "$SHELL"'),
            ("parallel-pipe-sh", "parallel --pipe sh"),
        )
    ],
    *[
        pytest.param(seat, f'echo x | parallel {flag} "$SHELL"',
                     "is rewritten by the shell" if seat == "zoned" else True,
                     id=f"{seat}-runner-list-lone-parallel-flag-{flag.lstrip('-')}")
        for seat in ("kong", "docs", "zoned")
        for flag in (
            "-k", "-u", "-t", "-r", "-m", "-X", "-0", "-q", "-v", "-g",
            "--tag", "--dry-run", "--pipepart", "--null", "--line-buffer", "--keep-order",
            "--ungroup", "--group", "--link", "--tty", "--bar",
            "--citation", "--skip-first-line", "--remove-rec-sep", "--joblog-append", "--number-of-cpus",
            "--number-of-cores", "--number-of-threads", "--number-of-sockets", "-h", "-V", "--xapply",
            "--cat", "--fifo", "--tmux", "--plain", "--exit",
        )
    ],
    *[
        pytest.param(seat, f"echo x | {form}", "cannot resolve" if (seat, name) == ("docs", "tee") else False,
                     id=f"{seat}-runner-list-lone-control-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, form in (
            ("docker-ls", "docker exec ctr ls"),
            ("kubectl-ls", "kubectl exec pod -- ls"),
            ("docker-i-echo", 'docker exec -i ctr echo "$SHELL" -s'),
            ("podman-latest", 'podman exec --latest ctr "$SHELL"'),
            ("podman-latest-false-container", 'podman exec --latest=false "$SHELL" echo'),
            ("podman-latest-true-container", 'podman exec --latest=true ctr "$SHELL"'),
            ("parallel-pipe-sh-item", "parallel --pipe sh ::: x"),
            ("sed", "sed 's/.*//'"),
            ("tee", 'tee "$LOG.txt"'),
            ("rg", 'rg -e "$PAT"'),
        )
        if seat != "zoned" or name != "tee"
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-target-first-control-{name}")
        for seat in ("orc", "kong", "zoned")
        for name, command in (
            ("python", "echo x | docker exec ctr python3 t.py $F -v"),
            ("unfed-docker", 'docker exec ctr "$SHELL" -s'),
            ("unfed-kubectl", 'kubectl exec pod -- "$SHELL" -s'),
        )
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | parallel --pipe \"bash -c 'sudo -s'\" ::: a",
                     REMOTE, id=f"{seat}-round2-nested-sudo")
        for seat in ("orc", "kong", "zoned")
    ],
    *[
        pytest.param(seat, 'sh -c "git -c alias.zap=\'!git update-ref refs/heads/x HEAD\' zap"',
                     "`!` alias", id=f"{seat}-round2-sh-c-shell-alias")
        for seat in ("kong", "docs")
    ],
    *[
        pytest.param(seat, "E=export; $E HOME=/x; git status", "HOME", id=f"{seat}-round2-dynamic-export-word")
        for seat in ("kong", "docs")
    ],
    pytest.param("zoned", 'echo \'git config --global x.y z\' | find . -exec "$SHELL" -s {} +',
                 REMOTE, id="zoned-round2-shell-find"),
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"target-first-{seat}-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, form in (
            ("frob-rewritten", 'frob host "$SHELL" -s'),
            ("make-rewritten", 'make target "$SHELL" -s'),
            ("frob-sh", "frob host sh -s"),
        )
    ],
    *[
        pytest.param(seat, command, False, id=f"target-first-{seat}-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, command in (
            ("ssh-status", "ssh host git status"),
            ("ssh-cat", 'echo x | ssh host "cat"'),
            ("xargs-echo", "echo x | xargs -0 -n1 echo"),
            ("env-status", "echo x | env FOO=1 git status"),
            ("frob-status", "echo x | frob host status"),
            ("frob-make", "echo x | frob host make test"),
            ("grep-sh", "echo x | grep -e sh file"),
            ("sort", "echo x | sort -r"),
        )
    ],
])
def test_config_write_round2(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("kong", 'python3 -Bc "print([1])"', False, id="kong-program-text-python-Bc"),
    pytest.param("kong", 'node --title="a\nb" -e "console.log([1])"', False,
                 id="kong-program-text-node-title-newline"),
    pytest.param("kong", 'python3 -uc "print([1])"', False, id="kong-program-text-python-uc"),
    *[
        pytest.param(seat, f'{prefix}{interp} {flag} "{code}"', False,
                     id=f"{seat}-program-text-{interp}-{n}-{fed}")
        for seat in ("zoned", "walled", "orc-only", "packages-lane", "orc", "kong", "designer", "docs")
        for n, code in enumerate(("print([1])", "print(a*)", "print({a,b})", "print(=git)", "print(x?y)",
                                  "print([x for x in a* if x < 2])", "print([x for x in {1,2} if x < 2])"), 1)
        for interp, flag in (("python3", "-c"), ("node", "-e"))
        for fed, prefix in (("bare", ""), ("fed", "echo x | "))
    ],
    *[
        pytest.param(seat, command, True, id=f"{seat}-program-text-{name}-substitution")
        for seat in ("zoned", "orc", "kong")
        for name, command in (
            ("python3", 'python3 -c "print($(git config --global x.y z))"'),
            ("node", 'node -e "console.log(`git config --global x.y z`)"'),
        )
    ],
    *[
        pytest.param(seat, command, refused, id=f"{seat}-perl-{case}")
        for seat in ("orc", "kong", "zoned", "walled", "packages-lane", "docs")
        for case, command, refused in (
            ("backticks", "perl -e 'print `git config --global x y`'", True),
            ("plain", "perl -e 'print 1'", False),
        )
    ],
    *[
        pytest.param(seat, command, refused, id=f"{seat}-ruby-{case}")
        for seat in ("orc", "kong", "zoned", "walled", "packages-lane", "docs")
        for case, command, refused in (
            ("backticks", "ruby -e 'print `git config --global x y`'", True),
            ("plain", "ruby -e 'print 1'", False),
        )
    ],
    *[
        pytest.param(seat, "ruby -e 'print %x(git config --global x y)'", True, id=f"{seat}-ruby-percent-x")
        for seat in ("orc", "kong", "zoned")
    ],
    *[
        pytest.param(seat, command, refused, id=f"{seat}-ruby-unread-{case}")
        for seat in ("orc", "kong")
        for case, command, refused in (
            ("here-string", "ruby - <<< 'print 1'", "stdin"),
            ("unknown-switch", "ruby -C x -e 'print %x(git config --global x y)'", True),
        )
    ],
    *[
        pytest.param(seat, '=python3 -c "-1"', refusal, id=f"{seat}-program-word-rewritten")
        for seat, refusal in (
            ("zoned", "the command word `=python3` is rewritten by the shell"),
            ("orc", "git config write outside the clone"),
            ("kong", "git config write outside the clone"),
        )
    ],
])
def test_program_text_argument(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)

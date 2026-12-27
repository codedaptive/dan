# codechi:test zit
import pytest

from zone_guard_config_seats import check_config_write, config_seat


_SINGLE_QUOTED_MAIL = "/home/test/repo/v2/bin/codeteam2 say /home/test/team-a/manifest/a.toml general Coord-a ANSWER creator 'Dry runs in wo/a/request-one, finished, no live lead. (1) make -n clean: allowed; make printed the clean recipe (cargo clean over the folder target, with plain-path, symlink and own-folder checks). (2) make -n tingclean: allowed; make printed the recipe (request-folder check, symlink check, rm -r of the folder .ccting). (3) make -n zone-clean CLEAN_DIRS := x: refused by the guard before make ran. Exact text: Zone guard: make with CLEAN_DIRS= (it would let a zone target delete folders the zone did not name); run make without setting CLEAN_DIRS. Nothing was removed.'"
_DOUBLE_QUOTED_MAIL = '/home/test/repo/v2/bin/codeteam2 say /home/test/team-b/manifest/b.toml general Coord-b ANSWER creator "Dry runs in zwt/b. (1) make -n clean: allowed by the guard, exit 0, output: CARGO_TARGET_DIR=/home/test/team-b/zwt/b/cargo-target cargo clean. (2) make -n tingclean: allowed by the guard, but Make has no such target: make: *** No rule to make target tingclean.  Stop. exit 2. (3) make -n zone-clean with CLEAN_DIRS := x: refused by the guard before Make ran: Zone guard: make with CLEAN_DIRS= (it would let a zone target delete folders the zone did not name); run make without setting CLEAN_DIRS. Nothing was cleaned."'
_G = "git config --global x.y z"
_SAY_FORMS = (
    ("codeteam", "codeteam say t.toml {channel} loop NOTE {to}"),
    ("codeteam2", "codeteam2 say t.toml {channel} loop NOTE {to}"),
    ("nowake-front", "codeteam2 say --no-wake t.toml {channel} loop NOTE {to}"),
    ("nowake-mid", "codeteam2 say t.toml {channel} --no-wake loop NOTE {to}"),
    ("nowake-abbrev", "codeteam2 say t.toml {channel} loop NOTE --no-w {to}"),
    ("ccdan", "ccdan say t.toml {channel} loop NOTE {to}"),
)


@pytest.mark.parametrize("seat,command,refused", [
    *[
        pytest.param(seat, f'codeteam say t.toml loop loop NOTE Orc "{text}"', False,
                     id=f"{seat}-say-punct-{name}")
        for seat in ("zoned", "kong", "orc")
        for name, text in (
            ("open-paren", "a ( b c"),
            ("close-paren", "a ) b c"),
            ("semicolon", "a ; b c"),
            ("question", "a ? b c"),
            ("open-bracket", "a [ b c"),
            ("close-bracket", "a ] b c"),
            ("star", "a * b c"),
            ("ampersand", "a & b c"),
            ("pipe", "a | b c"),
            ("newline", "a\nb c"),
        )
    ],
    *[
        pytest.param(seat, command, True, id=f"{seat}-say-exec-{form}")
        for seat in ("zoned", "kong", "orc")
        for form, command in (
            ("semicolon", 'codeteam say t.toml loop loop NOTE Orc "x"; git config --global x.y z'),
            ("and", 'codeteam say t.toml loop loop NOTE Orc "x" && git config --global x.y z'),
            ("newline", 'codeteam say t.toml loop loop NOTE Orc "x"\ngit config --global x.y z'),
        )
    ],
    *[
        pytest.param(seat, f'{prefix.format(channel=channel, to=to)} {body}', refused, id=f"{seat}-{form}-{case}")
        for seat in ("zoned", "kong", "orc")
        for form, prefix in _SAY_FORMS
        for case, channel, to, body, refused in (
            ("body-punct", "loop", "Orc", '"a (b); c? [d] * & | e"', False),
            ("body-question", "loop", "Orc", '"is it done?"', False),
            ("body-prose-command", "loop", "Orc", f'sh -c "{_G}"', False),
            ("body-substitution", "loop", "Orc", f'"x $({_G})"', True),
            ("body-backtick", "loop", "Orc", f'"x `{_G}`"', True),
            ("body-unquoted-substitution", "loop", "Orc", f'x $({_G})', True),
            ("body-unquoted-backtick", "loop", "Orc", f'x `{_G}`', True),
            ("body-equals-start", "loop", "Orc", '"=y z"', False),
            ("body-unquoted-glob", "loop", "Orc", "see a* now", False),
            ("channel-command", f'"sh -c \'{_G}\'"', "Orc", "hi", True),
            ("to-command", "loop", f'"sh -c \'{_G}\'"', "hi", True),
        )
    ],
    *[
        pytest.param(seat, f'{program} up sh -c "{_G}"', True,
                     id=f"{seat}-{program}-non-say")
        for seat in ("zoned", "kong", "orc")
        for program in ("codeteam", "codeteam2", "ccdan")
    ],
    *[
        pytest.param("zoned", f'{prefix.format(channel="loop", to="Orc")} "x $HOME"',
                     ("$RUNNER_INPUT",), id=f"zoned-{form}-body-variable")
        for form, prefix in _SAY_FORMS
    ],
    *[
        pytest.param("zoned", f'{prefix.format(channel=channel, to=to)} {body}', refused,
                     id=f"zoned-{form}-{case}")
        for form, prefix in _SAY_FORMS
        for case, channel, to, body, refused in (
            ("body-shape-question", "loop", "Orc", '"is it done?"', False),
            ("body-shape-glob", "loop", "Orc", '"is it a*"', False),
            ("body-shape-equals", "loop", "Orc", '"x =y"', False),
            ("body-literal-single", "loop", "Orc", "'cost $5'", False),
            ("body-literal-escaped", "loop", "Orc", r'cost \$5', False),
            ("body-literal-escaped-dq", "loop", "Orc", r'"cost \$5"', False),
            ("body-brace", "loop", "Orc", '"x ${HOME}"', ("$RUNNER_INPUT",)),
            ("body-positional", "loop", "Orc", '"cost $5"', ("$RUNNER_INPUT",)),
            ("channel-shape-question", '"is it done?"', "Orc", "hi", ("$RUNNER_INPUT",)),
            ("channel-shape-glob", '"is it a*"', "Orc", "hi", ("$RUNNER_INPUT",)),
            ("to-shape-equals", "loop", '"x =y"', "hi", ("$RUNNER_INPUT",)),
        )
    ],
    *[
        pytest.param("zoned", f'{program} {arguments}', ("$RUNNER_INPUT",),
                     id=f"zoned-{program}-{case}")
        for program in ("codeteam", "codeteam2", "ccdan")
        for case, arguments in (
            ("other-verb-shape", 'up "is it done?"'),
            ("bare-name-shape", '"is it done?"'),
        )
    ],
    *[
        pytest.param(seat, f'{prefix.format(channel="loop", to="Orc")} sh -c {variable}',
                     ("command word `$GIT_CMD` is rewritten",), id=f"{seat}-{form}-{case}")
        for seat in ("kong", "orc")
        for form, prefix in _SAY_FORMS
        for case, variable in (("body-variable-command", '"$GIT_CMD"'),
                               ("body-unquoted-variable-command", "$GIT_CMD"))
    ],
])
def test_config_write_every_seat(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("zoned", _SINGLE_QUOTED_MAIL, False, id="zoned-say-mail-single-quoted"),
    pytest.param("zoned", _DOUBLE_QUOTED_MAIL, False, id="zoned-say-mail-double-quoted"),
    pytest.param("kong", _SINGLE_QUOTED_MAIL, False, id="kong-say-mail-single-quoted"),
    pytest.param("kong", _DOUBLE_QUOTED_MAIL, False, id="kong-say-mail-double-quoted"),
    pytest.param("orc", _SINGLE_QUOTED_MAIL, False, id="orc-say-mail-single-quoted"),
    pytest.param("orc", _DOUBLE_QUOTED_MAIL, False, id="orc-say-mail-double-quoted"),
])
def test_say_mail_quoting_guard_text_allowed(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path / "devlop", seat, home=tmp_path), command, refused)


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("zoned", "make zone-clean CLEAN_DIRS=x",
                 ("make with CLEAN_DIRS=", "run make without setting CLEAN_DIRS"),
                 id="zoned-cleanup-make-clean-dirs"),
    pytest.param("zoned", "make -n zone-clean CLEAN_DIRS=x",
                 ("make with CLEAN_DIRS=", "run make without setting CLEAN_DIRS"),
                 id="zoned-cleanup-make-dry-clean-dirs"),
    pytest.param("zoned", "make -C ../../Other/repo clean",
                 ("make in `", "/workcrews/Other/repo`", "(not one of this lane's worktrees)"),
                 id="zoned-cleanup-make-clean-other-lane"),
    pytest.param("zoned", "rm -r ../../Other/repo/x",
                 ("rm `", "/workcrews/Other/repo/x`"),
                 id="zoned-cleanup-rm-other-lane"),
])
def test_cleanup_command_refused(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path / "devlop", seat, home=tmp_path), command, refused)


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param(seat, command, refused, id=f"{seat}-glob-{case}")
    for seat in ("zoned", "walled", "kong", "docs", "orc")
    for case, command, refused in (
        ("exec", f"echo *(e:'{_G}':)", True),
        ("combined", f"echo *(.e:'{_G}':)", True),
        ("sort-evaluated", f"echo *(oe:'{_G}':)", True),
        ("bracket-delimiter", f"echo *(e{{'{_G}'}})", True),
        ("say-body", f"codeteam2 say t.toml loop loop NOTE Orc *(e:'{_G}':)", True),
        ("runner-word", f"ccdan up *(e:'{_G}':)", True),
        ("function", "echo *(+f)", ("glob qualifier",)),
        ("keyword-unread-after-body", f"if(e:'{_G}':Z+f)", True),
        ("keyword-brace-after-body", f"if(e:'{_G}':{{a,b}})", True),
        ("keyword-ansi-after-body", f"if(e:'{_G}':$'\\x41')", True),
        ("keyword-ansi-function", "if(e:'ls':$'\\x2bf')", ("glob qualifier",)),
        ("keyword-expansion", "if(.$y)", ("glob qualifier",)),
        ("keyword-brace-in-body", f"if(e:{{'{_G}',x}}:)", ("glob qualifier",)),
        ("keyword-brace-then-function", "if(e:'ls':{.,/}+f)", ("glob qualifier",)),
        ("keyword-unclosed-expansion", "if(e:$y)", ("glob qualifier",)),
        ("keyword-word-unclosed-expansion", "then(e_ls$y)", ("glob qualifier",)),
        ("keyword-mode-function", "if(f+r+f)", ("glob qualifier",)),
        ("keyword-subshell-test", 'if(test -n "$x")', False),
        ("keyword-subshell", "if(true)", False),
        ("keyword-function", "if(+f)", ("glob qualifier",)),
        ("keyword-body-then-function", f"if(e:'{_G}':+f)", ("glob qualifier",)),
        ("brace-keyword-function", "echo { if(+f)", ("glob qualifier",)),
        ("unclosed-attribute", "ls !(node_modules)", False),
        ("keyword-subshell-substitution", "if(echo $(x))", False),
        ("format-percent", "git for-each-ref --format=%(refname:short)", False),
        ("keyword-word", f"echo then(e:'{_G}':)", True),
        ("double-paren", f"((echo *(e:'{_G}':)))", True),
        ("plain", "echo *(.)", False),
        ("sort-index", "echo *(om[1])", ("command word `om[1]` is rewritten",)),
        ("size-comparison", "echo *(Lk+3)", False),
        ("safe-exec", "echo *(e:'ls':)", False),
        ("quoted-say-body", f'codeteam2 say t.toml loop loop NOTE Orc "see *(e:\'{_G}\':)"', False),
        ("array-assignment", "a=(e:x: y)", False),
        ("function-definition", "f() { true; }", False),
        ("subshell", f"({_G})", True),
        ("substitution", f"echo $({_G})", True),
    )
])
def test_glob_qualifier_every_seat(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)

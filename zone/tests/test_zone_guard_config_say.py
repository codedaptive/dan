# codechi:test zit
import shlex

import pytest

from dan.hooks.zone_guard.decide import decide
from zone_guard_config_seats import check_config_write, config_seat


@pytest.mark.parametrize("seat,command,refused", [
    *[
        pytest.param(seat, command, False, id=f"{seat}-say-data-{form}")
        for seat in ("zoned", "kong", "orc")
        for form, command in (
            ("codeteam", 'codeteam say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
            ("quoted-semicolon", 'codeteam say t.toml loop loop NOTE Orc "x (y; z) is ready?"'),
            ("codeteam2", 'codeteam2 say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
            ("ccdan", 'ccdan say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
            ("path-codeteam", 'design/dan/bin/codeteam say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
        )
    ],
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
            ("substitution", 'codeteam say t.toml loop loop NOTE Orc "$(git config --global x.y z)"'),
            ("backtick", 'codeteam say t.toml loop loop NOTE Orc "`git config --global x.y z`"'),
            ("semicolon", 'codeteam say t.toml loop loop NOTE Orc "x"; git config --global x.y z'),
            ("and", 'codeteam say t.toml loop loop NOTE Orc "x" && git config --global x.y z'),
            ("newline", 'codeteam say t.toml loop loop NOTE Orc "x"\ngit config --global x.y z'),
        )
    ],
    pytest.param("zoned", 'codeteam say t.toml loop loop REQUEST Orc "is it done?"', False,
                 id="zoned-say-question-data"),
])
def test_config_write_every_seat(tmp_path, seat, command, refused):
    if refused in ("git-route", "lane-route"):
        if refused == "lane-route":
            home = tmp_path.resolve()
            ctx, cwd, _ = config_seat(home / "devlop", seat, real_files=True, home=home)
            patch = tmp_path / "up.diff"
            patch.write_text("diff --git a/other/out.txt b/other/out.txt\n"
                             "--- a/other/out.txt\n+++ b/other/out.txt\n"
                             "@@ -1 +1 @@\n-old\n+new\n")
            command = command.format(patch=shlex.quote(str(patch)))
        else:
            ctx, cwd, _ = config_seat(tmp_path, seat, real_files=True)
        reason = decide(ctx, "Bash", {"command": command}, cwd)
        assert reason is not None
        assert reason.startswith("GIT:") == (refused == "git-route")
    else:
        check_config_write(config_seat(tmp_path, seat), command, refused)

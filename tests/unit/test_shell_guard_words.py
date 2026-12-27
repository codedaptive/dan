# codechi:test zit

import pytest


from dan.hooks.words.segments import segments
from dan.hooks.words.tokens import tokens

from dan.hooks.harness_guard.echo_only import echo_only
from dan.hooks.harness_guard.edit_script import edit_script
from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.harness_guard.loop_readings import loop_readings
from dan.hooks.harness_guard.quoted_literal import quoted_literal


@pytest.mark.parametrize("command,mode,expected,protected,real", [
    pytest.param("echo '$X'", "words", ["echo", "$X"], "$", "", id="single-dollar"),
    pytest.param('echo "$X"', "words", ["echo", "$X"], "", "$", id="double-dollar"),
    pytest.param('echo "{a,b}"', "words", ["echo", "{a,b}"], "{},", "", id="double-braces"),
    pytest.param(r'echo "\$X"', "words", ["echo", "$X"], "$", "", id="double-escaped-dollar"),
    pytest.param(r'echo \{a,b\}', "words", ["echo", "{a,b}"], "{}", "", id="escaped-braces"),
    pytest.param("echo 'a'\"b\"", "words", ["echo", "ab"], "", "", id="adjacent-quotes"),
    pytest.param("cat <<'EOF'\n$X {a,b}\nEOF\n", "raw", "cat <<'EOF'\nEOF\n", "", "", id="quoted-heredoc"),
    pytest.param("cat <<EOF\n$X {a,b}\nEOF\n", "raw", "cat <<EOF\n$X {a,b}\nEOF\n", "", "", id="unquoted-heredoc"),
    pytest.param("python3 - <<'EOF'\nos.system(\"rm /x\")\nEOF\n", "words",
                 ["python3", "-", "<<", "EOF", "os.system(", "rm", "/x", ")", "EOF"], "", "",
                 id="quoted-heredoc-kept-for-interpreter"),
    pytest.param("cat <<'EOF' | sh\nrm /x\nEOF\n", "raw", "cat <<'EOF' | sh\nrm /x\nEOF\n", "", "",
                 id="quoted-heredoc-cat-piped-kept"),
    pytest.param("sh -c $(cat <<'EOF'\nrm /x\nEOF\n)", "raw", "sh -c $(cat <<'EOF'\nrm /x\nEOF\n)", "", "",
                 id="quoted-heredoc-cat-substitution-kept"),
    pytest.param("echo 'unclosed $X {a,b}", "raw", "echo 'unclosed $X {a,b}", "", "", id="unbalanced-quote"),
    pytest.param("echo $'it\\'s'; rm $V/x; echo 'word'", "raw",
                 "echo $'it\\'s'; rm $V/x; echo 'word'", "", "", id="ansi-quote-rest"),
    pytest.param("echo ", "error", None, "", "", id="stand-in-input"),
])
def test_quoted_literal(command, mode, expected, protected, real):
    if mode == "error":
        with pytest.raises(ValueError):
            quoted_literal(command)
        return
    result = quoted_literal(command)
    if mode == "raw":
        assert result == expected
        return
    words = [word for _, part, _ in segments(result) for word in part]
    assert [literal_text(word) for word in words] == expected
    assert all(char not in words[1] for char in protected)
    assert all(char in words[1] for char in real)


@pytest.mark.parametrize("plain,expected", [
    pytest.param(["sed", "-i", "s/x//", "f"], (True, {2}), id="sed-i"),
    pytest.param(["sed", "-Ei", "s", "f"], (True, {2}), id="sed-cluster"),
    pytest.param(["sed", "-i.bak", "s", "f"], (True, {2}), id="sed-suffix"),
    pytest.param(["sed", "-i", "", "s", "f"], (True, {2, 3}), id="sed-bsd-empty-suffix"),
    pytest.param(["sed", "--in-place=.b", "s", "f"], (True, {2}), id="sed-long-suffix"),
    pytest.param(["sed", "-e", "s", "-e", "t", "f"], (False, {2, 4}), id="sed-expressions"),
    pytest.param(["sed", "-i", "--", "s", "f"], (True, {3}), id="sed-end-options"),
    pytest.param(["perl", "-pi", "-e", "s", "f"], (True, {3}), id="perl-pi"),
    pytest.param(["perl", "-i", "-Mstrict", "-e", "s", "f"], (True, {4}), id="perl-module"),
    pytest.param(["perl", "-pi", "prog.pl", "f"], (True, {2}), id="perl-program-file"),
    pytest.param(["do", "sed", "-Ei", "s", "f"], (True, {3}), id="do-sed"),
    pytest.param(["then", "perl", "-pi", "-e", "s", "f"], (True, {4}), id="then-perl"),
])
def test_edit_script(plain, expected):
    assert edit_script(plain) == expected


@pytest.mark.parametrize("headers,readings,variables,expected", [
    pytest.param([["for", "f", "in", "a", "b"]], [{}], {}, [{"f": "a"}, {"f": "b"}], id="two-values"),
    pytest.param([["for", "f", "in", "a", "b"], ["for", "g", "in", "1", "2"]], [{}], {},
                 [{"f": "a", "g": "1"}, {"f": "a", "g": "2"},
                  {"f": "b", "g": "1"}, {"f": "b", "g": "2"}], id="nested"),
    pytest.param([["for", "f", "in", "$NOPE"]], [{}], {}, [{"f": "$f"}], id="unknown-value"),
    pytest.param([["for", "f"]], [{}], {}, [{"f": "$f"}], id="no-in"),
    pytest.param([["for", "f", "in"] + [str(i) for i in range(257)]], [{}], {}, [{"f": "$f"}], id="over-limit"),
    pytest.param([["echo", "x"]], [{"f": "a"}], {}, [{"f": "a"}], id="not-for"),
])
def test_loop_readings(headers, readings, variables, expected):
    for words in headers:
        readings = loop_readings(words, readings, variables)
    assert readings == expected


@pytest.mark.parametrize("plain,words,expected", [
    pytest.param(["echo", "x"], ["echo", "x"], True, id="echo"),
    pytest.param(["printf", "%s", "x"], ["printf", "%s", "x"], True, id="printf"),
    pytest.param(["echo", "$(cmd)"], ["echo", "$(cmd)"], False, id="command-substitution"),
    pytest.param(["echo", "`cmd`"], ["echo", "`cmd`"], False, id="backtick"),
    pytest.param(["echo", "<(cmd)"], ["echo", "<(cmd)"], False, id="input-process-substitution"),
    pytest.param(["echo", ">(cmd)"], ["echo", ">(cmd)"], False, id="output-process-substitution"),
    pytest.param(["cat", "x"], ["cat", "x"], False, id="other-program"),
    pytest.param(["do", "echo", "x"], ["do", "echo", "x"], True, id="do-echo"),
])
def test_echo_only(plain, words, expected):
    assert echo_only(plain, words) is expected


@pytest.mark.parametrize("command, expected", [
    ("(( 1 << x ))\ngit branch -D zone/x\nx",
     ["((", "1", "<<", "x", ")", ")", ";", "git", "branch", "-D", "zone/x", ";", "x"]),
    ("echo $(( 1 << x ))\ngit branch -D zone/x\nx\n))",
     ["echo", "$", "((", "1", "<<", "x", ")", ")", ";", "git", "branch", "-D", "zone/x", ";", "x", ";", ")", ")"]),
    ("(( 1 << x \ngit branch -D zone/x\nx",
     ["((", "1", "<<", "x", ";", "git", "branch", "-D", "zone/x", ";", "x"]),
    ("cat <<<E\ngit branch -D zone/x\nE",
     ["cat", "<<<", "E", ";", "git", "branch", "-D", "zone/x", ";", "E"]),
    ("(( x = 1 << 2 )); cat <<'E'\nbody\nE",
     ["((", "x", "=", "1", "<<", "2", ")", ")", ";", "cat", "<<", "E"]),
], ids=[
    "arithmetic-shift",
    "dollar-arithmetic-shift",
    "unclosed-arithmetic",
    "here-string",
    "heredoc-after-arithmetic",
])
def test_tokens(command, expected):
    assert tokens(command) == expected

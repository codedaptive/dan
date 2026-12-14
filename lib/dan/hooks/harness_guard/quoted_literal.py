import re

from dan.hooks.harness_guard.feeds_cat import feeds_cat
from dan.hooks.harness_guard.stand_ins import STAND_INS
from dan.hooks.words.shell_text import COMMENT_AFTER

# A here-document operator: `<<WORD` or `<<-WORD`, its delimiter quoted whole (`'WORD'`, `"WORD"`) or led by a
# backslash (`\WORD`), which makes its body text; never the here-string `<<<`.
_HEREDOC = re.compile(r"(?<!<)<<(?!<)(-?)[ \t]*(?:(['\"])([A-Za-z_][\w.-]*)\2|(\\)?([A-Za-z_][\w.-]*))")
_PROTECT = str.maketrans(STAND_INS)
# Inside double quotes `$` and the backtick still expand unless escaped; the rest of STAND_INS are literal there.
_LITERAL_IN_DOUBLE = set("{},*?[]~")
_COMMANDS = ("$(", "${", "`")       # a `${` reaches here only when it is not a plain `${NAME}` (_NAME)
_NAME = re.compile(r"\$\{[A-Za-z_]\w*\}")
_SINGLE = re.compile(r"'[^']*'")
# A quoted here-document body kept as words: its quotes and backslashes, and the characters that would end the part
# or read as a redirect, become spaces (so shlex reads every line and nothing in the body splits the part); each
# expansion character becomes its stand-in.
_BODY_WORDS = str.maketrans({**{c: " " for c in "'\"\\;&|<>"}, **STAND_INS})


def quoted_literal(cmd: str) -> str:
    """cmd with each character of STAND_INS that the shell takes literally replaced by its stand-in: every one inside
    single quotes; inside double quotes all but `$` and the backtick, and those two when a backslash escapes them;
    outside quotes one a backslash escapes. The backslash of an escape so replaced is dropped, as the shell drops it.
    A comment and an unquoted here-document's body are kept as written (that body can run `$(...)`), and so is the
    rest of cmd from a double-quoted string holding a command or a `${...}` other than `${NAME}` (_double), and from
    an ANSI-C `$'...'`, whose backslash escapes (`\'`) a single-quote match would misread. A quoted-delimiter
    here-document's body is dropped as text when it feeds a cat whose output goes to no command (feeds_cat); for any
    other command it stays as words of its part, protected (_BODY_WORDS), so a write verb and a path in it are judged
    as words, as an interpreter's code (`python3 - <<'EOF'`) may run them. Open gaps: a shell reading such a body
    (`bash <<'EOF'`) is not judged as a command line, and a `$HOME` or other expansion in it is protected (literal),
    so a shell the interpreter runs expands what the guard did not. Its operator and delimiter lines stay (segments' command_newlines finds where the body ends by its
    delimiter line). From a quote that is never closed the rest is kept as written, so segments still reads it as it
    reads any unbalanced quote. Raises ValueError when cmd already holds a stand-in, which the guard would misread as
    the character it stands for."""
    if not set(STAND_INS.values()).isdisjoint(cmd):
        raise ValueError("the command holds a private-use character the guard uses as a stand-in")
    out, pending, i = [], [], 0
    while i < len(cmd):
        i = _step(cmd, out, i, pending)
    return "".join(out)


def _step(cmd, out, i, pending):
    """Appends the protected text at i to out and returns where the next piece starts."""
    c = cmd[i]
    if cmd.startswith("$'", i):
        out.append(cmd[i:])
        return len(cmd)
    if c in "'\"":
        quoted = _single(cmd, i) if c == "'" else _double(cmd, i)
        if quoted is None:
            out.append(cmd[i:])
            return len(cmd)
        out.append(quoted[0])
        return quoted[1]
    if c == "\\":
        out.append(STAND_INS.get(cmd[i + 1:i + 2]) or cmd[i:i + 2])
        return i + 2
    if c == "#" and (i == 0 or cmd[i - 1] in COMMENT_AFTER):
        end = cmd.find("\n", i)
        end = len(cmd) if end < 0 else end
        out.append(cmd[i:end])
        return end
    if c == "<" and (m := _HEREDOC.match(cmd, i)):
        quoted = m[2] or m[4]
        pending.append((m[1] == "-", _body_text(cmd, i) if quoted else None, m[3] or m[5]))
        out.append(m.group())
        return m.end()
    out.append(c)
    if c == "\n" and pending:
        i += 1
        for dash, text, word in pending:
            i = _body(cmd, out, i, dash, text, word)
        pending.clear()
        return i
    return i + 1


def _single(cmd, i):
    """(the single-quoted string opened at i, every stand-in character in it protected; the index after it), or None
    when it is never closed."""
    m = _SINGLE.match(cmd, i)
    return (m.group().translate(_PROTECT), m.end()) if m else None


def _double(cmd, i):
    """(the double-quoted string opened at i, protected as quoted_literal says; the index after it), or None when it
    is never closed or holds a `$(`, a backtick or a `${` other than `${NAME}`: where those end inside the quotes
    takes a parse of the command they run (its comments, heredocs, nested quotes), so the rest of cmd is kept as
    written rather than risk protecting a character the inner command expands."""
    text, j = ['"'], i + 1
    while j < len(cmd):
        c = cmd[j]
        if c == '"':
            return "".join(text) + '"', j + 1
        if c == "\\":
            escaped = cmd[j + 1:j + 2]
            text.append(STAND_INS[escaped] if escaped in ("$", "`") else "\\" + STAND_INS.get(escaped, escaped))
            j += 2
        elif m := _NAME.match(cmd, j):
            text.append(m.group())
            j = m.end()
        elif cmd.startswith(_COMMANDS, j):
            return None
        else:
            text.append(STAND_INS[c] if c in _LITERAL_IN_DOUBLE else c)
            j += 1
    return None


def _body_text(cmd, at):
    """What a quoted here-document body opened by the operator at `at` turns each of its lines (newline included)
    into: nothing when it feeds cat, else its words (_BODY_WORDS)."""
    return (lambda line: "") if feeds_cat(cmd, at) else (lambda line: line.translate(_BODY_WORDS))


def _body(cmd, out, start, dash, text, word):
    """Appends one here-document body from start, up to and with its delimiter line (tab-indented for `<<-`), to out,
    each body line as written, or as `text` (_body_text) gives it for a quoted delimiter; returns the index after the
    delimiter line, or the end of cmd when there is none (the shell reads the body to the end)."""
    while start < len(cmd):
        end = cmd.find("\n", start)
        end = len(cmd) if end < 0 else end
        line = cmd[start:end]
        if (line.lstrip("\t") if dash else line) == word:
            out.append(cmd[start:end + 1])
            return end + 1
        out.append(cmd[start:end + 1] if text is None else text(cmd[start:end + 1]))
        start = end + 1
    return len(cmd)

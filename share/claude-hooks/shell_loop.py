"""has_loop: does a shell command hold a loop (Bob's ruling on Q-rm-check, creator #4554, 2026-11-16)?

A loop is `for`, `while` or `until` used as a shell keyword: an unquoted word where a command starts (at the start,
after a newline, `;`, `&`, `|`, `(`, `$(`, a backtick, `{`, `!`, `time` or a keyword that opens a body). The same
word anywhere else is an argument, and a quoted or escaped one is never a keyword, as in the shell itself. Comments
and here-document bodies are not commands. shell-loop-guard.py refuses a Bash call when this says yes."""
import re

LOOPS = {"for", "while", "until"}
# What a command can follow: separators, openers and the keywords after which a command starts.
STARTS = {None, "\n", ";", "&", "|", "(", "$(", "`", "{", "!", "time", "if", "then", "else", "elif", "do"}
# A here-document's body and end line; the line that opens it stays, since a pipeline can go on after `<<EOF`.
HEREDOC = re.compile(r"(<<-?[ \t]*(['\"]?)(\w+)\2[^\n]*\n).*?^[ \t]*\3[ \t]*$", re.S | re.M)


def _tokens(cmd):
    """(text, quoted) for each word, and (op, None) for each separator or opener, in order."""
    out, word, quoted, i, ticks = [], [], False, 0, False

    def end():
        nonlocal word, quoted
        if word:
            out.append(("".join(word), quoted))
        word, quoted = [], False

    while i < len(cmd):
        c = cmd[i]
        if c in " \t":
            end()
        elif c == "#" and not word:
            while i + 1 < len(cmd) and cmd[i + 1] != "\n":
                i += 1
        elif c in "'\"":
            close = cmd.find(c, i + 1) if c == "'" else _dquote_end(cmd, i + 1)
            close = len(cmd) if close < 0 else close
            word.append(cmd[i + 1:close])
            quoted, i = True, close
        elif c == "\\":
            word.append(cmd[i + 1:i + 2])
            quoted, i = True, i + 1
        elif c == "$" and cmd[i + 1:i + 2] == "(":
            end()
            out.append(("$(", None))
            i += 1
        elif c == "`":
            end()
            ticks = not ticks
            out.append(("`" if ticks else "`end", None))
        elif c in "\n;&|()<>":
            end()
            out.append((c, None))
        else:
            word.append(c)
        i += 1
    end()
    return out


def _dquote_end(cmd, i):
    """The index of the `"` closing a double-quoted string that starts at i, skipping escaped characters."""
    while i < len(cmd):
        if cmd[i] == "\\":
            i += 2
            continue
        if cmd[i] == '"':
            return i
        i += 1
    return -1


def has_loop(cmd):
    """True when cmd runs a for, while or until loop."""
    before = None
    for text, quoted in _tokens(HEREDOC.sub(r"\1", (cmd or "").replace("\\\n", ""))):
        if quoted is False and text in LOOPS and before in STARTS:
            return True
        before = text if (quoted is None or (quoted is False and text in STARTS)) else "word"
    return False

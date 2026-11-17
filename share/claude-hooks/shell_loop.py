"""has_loop: does a shell command hold a loop (Bob's ruling on Q-rm-check, creator #4554, 2026-11-16)?

A loop is `for`, `while` or `until` used as a shell keyword: an unquoted, unescaped word in command position. A
command starts at the start, after a newline, `;`, `&`, `|`, `(`, `$(` or an opening backtick, and after a reserved
word that was itself in command position (`{`, `!`, `time`, `if`, `then`, `else`, `elif`, `do`, `while`, `until`).
The same word anywhere else is an argument, and a quoted or escaped one is never a keyword, as in the shell. A
`$(...)` or backtick substitution runs a command even inside double quotes, so its text is read as commands there too
(codeteam-jj Kong, #4563); single quotes hold no substitution. Comments and here-document bodies are not commands.
shell-loop-guard.py refuses a Bash call when this says yes."""
import re

LOOPS = {"for", "while", "until"}
OPENS = {"\n", ";", "&", "|", "(", "$(", "`"}                      # operators after which a command starts
RESERVED = {"{", "!", "time", "if", "then", "else", "elif", "do", "while", "until"}
# A here-document's body and end line; the line that opens it stays, since a pipeline can go on after `<<EOF`.
HEREDOC = re.compile(r"(<<-?[ \t]*(['\"]?)(\w+)\2[^\n]*\n).*?^[ \t]*\3[ \t]*$", re.S | re.M)


def _skip(s, i, close):
    """The index just past the quote or substitution that opened before i and ends with close ("'", '"', ")" or
    "`"), or len(s) when it never ends. Inside a double quote or a $(...), quotes and $(...) nest."""
    depth = 1
    while i < len(s):
        c = s[i]
        if c == "\\" and close != "'":
            i += 2
            continue
        if c == close and (close != ")" or depth == 1):
            return i + 1
        if close == ")" and c == "(":
            depth += 1
        elif close == ")" and c == ")":
            depth -= 1
        elif close in '")' and c in "'\"" and not (close == '"' and c == "'"):
            i = _skip(s, i + 1, c)
            continue
        elif close in '")' and c == "$" and s[i + 1:i + 2] == "(":
            i = _skip(s, i + 2, ")")
            continue
        elif close in '")' and c == "`":
            i = _skip(s, i + 1, "`")
            continue
        i += 1
    return len(s)


def _substitutions(text):
    """The command text of each $(...) and backtick substitution at the top of a double-quoted string's text."""
    i = 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == "$" and text[i + 1:i + 2] == "(":
            end = _skip(text, i + 2, ")")
            yield "$(", text[i + 2:end - 1]
            i = end
        elif text[i] == "`":
            end = _skip(text, i + 1, "`")
            yield "`", text[i + 1:end - 1]
            i = end
        else:
            i += 1


def _tokens(cmd):
    """(text, quoted) for each word, and (op, None) for each operator, in order; a substitution inside double quotes
    comes out as its opener, its own tokens and a closer, ahead of the word that holds it."""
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
            close = _skip(cmd, i + 1, c)
            text = cmd[i + 1:close - 1]
            for opener, inner in (_substitutions(text) if c == '"' else ()):
                out += [(opener, None), *_tokens(inner), (")" if opener == "$(" else "`end", None)]
            word.append(text)
            quoted, i = True, close - 1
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


def has_loop(cmd):
    """True when cmd runs a for, while or until loop."""
    starts = True
    for text, quoted in _tokens(HEREDOC.sub(r"\1", (cmd or "").replace("\\\n", ""))):
        if quoted is None:
            starts = text in OPENS
        elif quoted is False and starts and text in LOOPS:
            return True
        else:
            starts = starts and quoted is False and text in RESERVED
    return False

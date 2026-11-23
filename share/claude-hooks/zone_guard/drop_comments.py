# The characters after which an unquoted `#` starts a comment: whitespace and the shell's operator characters.
_BREAKS = frozenset(" \t\n;&|()<>")


def drop_comments(cmd: str) -> str:
    """`cmd` without its comments. A `#` starts a comment at the start of the text or of a line, or after whitespace
    or one of ; & | ( ) < >, when it is outside single and double quotes, outside every `${...}` parameter expansion
    and not escaped. A backslash escapes the next character outside quotes and inside double quotes; nothing escapes
    inside single quotes. Outside single quotes each `${` opens one level of expansion and a `}` closes one while a
    level is open, so `${x:- #}` is text. The comment runs to the end of its line and the newline stays, so the next
    line is still a command. `$#`, `${#x}`, `${x:- #}`, `a#b`, `'#'` and `"#"` are not comments."""
    out, quote, i, boundary, depth = [], "", 0, True, 0
    while i < len(cmd):
        c = cmd[i]
        if c == "#" and boundary and not depth:
            end = cmd.find("\n", i)
            i = len(cmd) if end < 0 else end
            continue
        if c == "\\" and quote != "'":
            out.append(cmd[i:i + 2])
            i, boundary = i + 2, False
            continue
        if c in "'\"" and quote in ("", c):
            quote = "" if quote else c
        elif quote != "'":
            depth += cmd.startswith("${", i) - (c == "}" and depth > 0)
        out.append(c)
        boundary = not quote and c in _BREAKS
        i += 1
    return "".join(out)

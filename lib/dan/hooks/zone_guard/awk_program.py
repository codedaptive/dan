import re

from dan.hooks.zone_guard.awk_loads import awk_loads
from dan.hooks.zone_guard.awk_scan import awk_scan
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.deny import deny

# Tokens that end a statement.
_ENDS = frozenset((";", "\n", "}"))
# The string escapes read: a literal holding any other (an octal or \x code, a backslash-newline) is refused.
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "/": "/"}
_ESCAPE = re.compile(r"\\(.)", re.S)


def _end(toks, j):
    """The index of the first token from j that ends the expression starting there: a statement end, or a `)` or `]`
    that closes a bracket opened before j; len(toks) when none does."""
    depth = 0
    for k in range(j, len(toks)):
        t = toks[k][1]
        if depth == 0 and (t in _ENDS or t in (")", "]")):
            return k
        depth += (t in ("(", "[")) - (t in (")", "]"))
    return len(toks)


def _start(toks, i):
    """The index of the first token of the operand that ends before toks[i] (the command of a `| getline`)."""
    depth = 0
    for k in range(i - 1, -1, -1):
        t = toks[k][1]
        depth += (t in (")", "]")) - (t in ("(", "["))
        if depth < 0 or (depth == 0 and (t in _ENDS or t in ("{", ","))):
            return k + 1
    return 0


def _judge(text, toks, a, b, judge, named=None, *, strict=True):
    """Calls `judge` with the value of toks[a:b] when it is one string literal, its escapes read (_ESCAPES; a literal
    holding any other escape is refused, naming it); else refuses the awk text of the tokens `named` (first, last;
    default the tokens a to b - 1, or the one before a when there are none), which awk builds at run time."""
    if b == a + 1 and toks[a][0] == "str":
        literal = toks[a][1]
        if any(e not in _ESCAPES for e in _ESCAPE.findall(literal[1:-1])):
            if not strict:
                return
            deny(f"awk `{literal}`: a string escape the guard does not read (an octal or \\x code, a "
                 f"backslash-newline), so it cannot judge the text awk makes of it; write the characters out")
        judge(_ESCAPE.sub(lambda m: _ESCAPES[m[1]], literal[1:-1]))
        return
    if not strict:
        return
    first, last = named or (min(a, b - 1), b - 1)
    last = min(last, len(toks) - 1)
    deny(f"awk `{text[toks[first][2]:toks[last][3]]}`: a command or path awk builds at run time, which the guard "
         f"cannot judge; write it as one string literal")


def _redirects(ctx, text, toks, cwd, check_command, strict):
    """Judges each output redirect of a print or printf statement, at the statement's own bracket depth (_target)."""
    depth, printing = 0, None
    for i, (kind, tok, *_) in enumerate(toks):
        depth += (tok in ("(", "[")) - (tok in (")", "]"))
        if tok in _ENDS:
            printing = None
        elif kind == "name" and tok in ("print", "printf"):
            printing = depth
        elif printing == depth and tok in (">", ">>", "|", "|&"):
            _target(ctx, text, toks, i, cwd, check_command, strict)
            printing = None


def _target(ctx, text, toks, i, cwd, check_command, strict):
    """Judges the target of the print redirect toks[i]: after `>` or `>>` a write by check_write, after `|` or `|&`
    the line `true | <command>` (its stdin fed, as awk feeds it); a `| getline` there is no target."""
    if toks[i][1] in (">", ">>"):
        if strict:
            _judge(text, toks, i + 1, _end(toks, i + 1), lambda p: check_write(ctx, p, cwd, "awk", literal=True))
    elif toks[i + 1:i + 2] and toks[i + 1][1] != "getline":
        _judge(text, toks, i + 1, _end(toks, i + 1), lambda c: check_command(ctx, f"true | {c}", cwd), strict=strict)


def _calls(ctx, text, toks, cwd, check_command, strict):
    """Judges each system() call and `| getline` command of the program `text` (its tokens `toks`) as a shell line,
    and refuses @load and @include, which load code, and an indirect call `@f(`, which may reach system(); any
    other `@` name (a file operand such as `node_modules/@types/x`, or @namespace) is data."""
    for i, (kind, tok, *_) in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else ("", "")
        after = toks[i + 2][1] if i + 2 < len(toks) else ""
        if kind == "name" and tok == "system" and nxt[1] == "(":
            close = _end(toks, i + 2)
            _judge(text, toks, i + 2, close, lambda c: check_command(ctx, c, cwd), (i, close), strict=strict)
        elif tok in ("|", "|&") and nxt[1] == "getline":
            _judge(text, toks, _start(toks, i), i, lambda c: check_command(ctx, c, cwd), strict=strict)
        elif strict and tok == "@":
            _at(nxt, after)


def _at(name, after):
    """Refuses the `@` before the token `name` (`after` the text of the token after it) when it is @load or
    @include, which load code, or an indirect call `@f(`, which may reach system()."""
    if name[0] == "name" and (name[1] in ("load", "include") or after == "("):
        deny(f"awk `@{name[1]}`: code awk loads or calls by name, which the guard cannot judge")


def awk_program(ctx, words: list[str], cwd: str | None, *, config_judge=None) -> None:
    """Judges the commands and writes of the awk command `words` (awk, gawk, mawk or nawk), run from `cwd`. Which
    awk runs, and so which words are its options and which its program, is not known (macOS's awk takes an option
    it does not know as nothing, so the word after it is the program), so every word after the command word is read
    as awk text (awk_scan): braces, comparisons, `;`, strings and regexes are data, and a file name or a -v value
    holds nothing judged. An option that loads or includes code is refused first (awk_loads). The command of a
    system() call and of a `| getline` is judged as a shell line by check_command (_calls), and so are a print or
    printf statement's `>`, `>>`, `|` and `|&` targets (_redirects). Each must be one string literal: one awk builds
    at run time (`system($0)`, `print > $2`) is refused, naming its text. A `>` outside a print or printf statement,
    or inside brackets within one, is a comparison. Each is judged with ctx.state.REFEED held at 0, so a runner's INPUT
    in it is refused as a command word, as on any line. Limits: a program file (-f, --file, -E, --exec, -W file=,
    -W exec=) is not read."""
    strict = config_judge is None
    check_command = config_judge or ctx.check_command
    if strict:
        awk_loads(words[1:])
    held, ctx.state.REFEED = ctx.state.REFEED, 0
    try:
        for text in words[1:]:
            toks = awk_scan(text)
            _calls(ctx, text, toks, cwd, check_command, strict)
            _redirects(ctx, text, toks, cwd, check_command, strict)
    finally:
        ctx.state.REFEED = held

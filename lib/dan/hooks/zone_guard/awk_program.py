import re

from dan.hooks.zone_guard.awk_loads import awk_loads
from dan.hooks.zone_guard.awk_scan import awk_scan
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.refuse_global_gitconfig import refuse_global_gitconfig
from dan.hooks.words.deny import deny

_ENDS = frozenset((";", "\n", "}"))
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
    """Pass one readable literal to `judge`. Refuse other expressions and unread escapes, naming the awk
    text in strict mode and using the config-write refusal otherwise."""
    if b == a + 1 and toks[a][0] == "str":
        literal = toks[a][1]
        if any(e not in _ESCAPES for e in _ESCAPE.findall(literal[1:-1])):
            if not strict:
                deny(f"git config write outside the clone: awk `{literal}` holds a string escape the guard does not "
                     f"read (an octal or \\x code, a backslash-newline), so it cannot tell whether the command changes "
                     f"git config outside the clone (ruling R-1); write the characters out")
            deny(f"awk `{literal}`: a string escape the guard does not read (an octal or \\x code, a "
                 f"backslash-newline), so it cannot judge the text awk makes of it; write the characters out")
        judge(_ESCAPE.sub(lambda m: _ESCAPES[m[1]], literal[1:-1]))
        return
    first, last = named or (min(a, b - 1), b - 1)
    last = min(last, len(toks) - 1)
    if not strict:
        deny(f"git config write outside the clone: awk `{text[toks[first][2]:toks[last][3]]}` is a command awk builds "
             f"at run time, so the guard cannot tell whether it changes git config outside the clone (ruling R-1); "
             f"write it as one string literal")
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
    def write(path):
        refuse_global_gitconfig(ctx, path, cwd, "awk")
        if strict:
            check_write(ctx, path, cwd, "awk", literal=True)

    if toks[i][1] in (">", ">>"):
        _judge(text, toks, i + 1, _end(toks, i + 1), write, strict=strict)
    elif toks[i + 1:i + 2] and toks[i + 1][1] != "getline":
        _judge(text, toks, i + 1, _end(toks, i + 1), lambda c: check_command(ctx, f"true | {c}", cwd), strict=strict)


def _calls(ctx, text, toks, cwd, check_command, strict):
    """Judges each system() call and `| getline` command of the program `text` (its tokens `toks`) as a shell line,
    and in strict mode refuses @load, @include and indirect calls like `@f(`, which may reach system(); any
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
        deny(f"awk `@{name[1]}`: code awk loads or calls by name, which the guard cannot judge; "
             "drop the @load, @include or the indirect call")


def awk_program(ctx, words: list[str], cwd: str | None, *, config_judge=None) -> None:
    """Scan every argument as awk text, without reading program files. Commands in system(), getline pipes
    and print or printf pipes must be single readable literals. Pass them to `config_judge` when supplied,
    otherwise to `ctx.check_command`. Both check config redirects; only the latter checks other writes, loads and indirect calls."""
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

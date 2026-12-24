import os
import re

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.argument_commands import ESCAPE, argument_commands
from dan.hooks.zone_guard.awk_program import awk_program
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.placeholder_program import placeholder_program
from dan.hooks.zone_guard.read_only_agent import read_only_agent_refusal
from dan.hooks.zone_guard.runner_arguments import runner_arguments
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.words.substitutions import substitutions

from dan.hooks.zone_guard.check_command_word import INPUT

# A `{...}` placeholder (`{}`, `{1}`, `{.}`): the runner puts its input there.
_FILLED = re.compile(r"\{[^{}]*\}")
# A `{...}` the shell runs commands in: a brace group (`{` is a group only as its own word, so followed by a blank),
# or a `{...}` holding a separator or a substitution (`{a;git ...}`, `{a $(git ...)}`). _FILLED makes each INPUT.
_GROUP = re.compile(r"\{\s|\{[^{}]*(?:[;&|<>]|\$\(|`)")
# Commands that print, search, compare, copy, describe, make or change the files their arguments name and never run
# them: lanes search and print prose about git all the time (`echo git branch -D x`), so their arguments are not
# judged. sed, perl and find are left out: they can run a command; so are less and more (macOS more is less: its `+`
# and `!` commands), man (its -P pager) and rsync (its -e shell command). rg runs only its --pre value
# (runner_arguments). awk's words are read as awk, not as shell lines (_AWKS).
_NOT_RUNNERS = frozenset("""
echo printf grep egrep fgrep ggrep cat head tail wc which type whatis apropos ls jq diff cmp column
cut tr sort uniq nl fold test [ cp mv rm install ln ditto link stat mkdir rmdir touch truncate unlink chmod chown
""".split())
_MESSAGE_TAKERS = frozenset(("codeteam-land", "ccwuji"))
_SAYERS = frozenset(("codeteam", "codeteam2"))
# The awks: awk_program reads their words as awk, whose braces, `;`, `|` and `>` are data a shell line would not be.
_AWKS = frozenset(("awk", "gawk", "mawk", "nawk"))


def _judge(ctx, program, rest, cwd, envs):
    """Judges the program word `program` of a command an unlisted runner may run with the words `rest` after it, each
    `{...}` in them made INPUT and INPUT appended: a word the shell rewrites (shell_rewrites: `$G`, a glob, `=git`, a
    substitution), which may be git (check_git, with `envs`); else git's words by check_git, by its basename;
    any other program's words are not judged here. With no words after it, it runs no subcommand (`which git`) and
    passes; so does a rewritten word followed by options only, which name
    no subcommand (`pytest $(git ls-files tests) -q`), and any other program (`stat $A $B`). A role that runs git
    read-only is judged first (read_only_agent_refusal, dashed git programs included)."""
    if not rest:
        return
    filled = [*(_FILLED.sub(INPUT, w) for w in rest), INPUT]
    name = os.path.basename(program)
    guessed = shell_rewrites(program)
    if guessed and all(w.startswith("-") for w in rest):
        return
    if why := read_only_agent_refusal(ctx, program, filled, envs, guessed=guessed):
        deny(PKG_ROUTE + why)
    if guessed or name == "git":
        check_git(ctx, filled, cwd, envs)


def _line_runs(ctx, commands, cwd, envs):
    """Judges each command of `commands` (argument_commands' tuples) whose program word the shell rewrites by _judge
    with its own words; True when one runs a program outside _NOT_RUNNERS (git and another unlisted runner among
    them), or a runner strip_prefix reads (env -S, sudo -s)."""
    runs = False
    for _, own, rest in commands:
        if rest and shell_rewrites(rest[0]):
            _judge(ctx, rest[0], rest[1:], cwd, envs)
        elif own.get(" split") or (rest and os.path.basename(rest[0]) not in _NOT_RUNNERS):
            runs = True
    return runs


def _refeed(ctx, line, raw, cwd):
    """Judges the re-fed `line` by check_command, with ctx.state.REFEED raised for the call so check_command_word does
    not refuse INPUT as a command word there, but inner_git refuses a segment INPUT leads with any other word after
    it (placeholder_program). Not raised when the argument `raw` it came from (before _FILLED) holds a `{...}` the
    shell runs commands in (_GROUP): _FILLED makes all of it INPUT, so a refused INPUT is the only judgment of the
    commands inside it (`parallel '{ git branch -D zone/x; }' ::: a`, `'{a;git branch -D zone/x}'`)."""
    check_command = ctx.check_command
    if _GROUP.search(raw):
        check_command(ctx, line, cwd)
        return
    ctx.state.REFEED += 1
    try:
        check_command(ctx, line, cwd)
    finally:
        ctx.state.REFEED -= 1


def _takes_message(cmd, words):
    """Whether the arguments of the command `words` (its basename `cmd`) are message text: any of _MESSAGE_TAKERS, or
    the `say` of one of _SAYERS."""
    return cmd in _MESSAGE_TAKERS or (cmd in _SAYERS and words[1:2] == ["say"])


def inner_git(ctx, cmd, words, cwd, envs):
    """In a lane session, judges the git commands that the command `words` (its basename `cmd`, neither git nor one
    of _NOT_RUNNERS, nor one that takes message text, _takes_message) may run with its arguments
    (runner_arguments: rg's --pre value only, and never the code another language's interpreter is given), for a
    runner nobody listed (`parallel git branch -D ::: zone/x`). An awk (_AWKS) is judged by awk_program, which reads
    its program as awk, and none of its arguments is judged as below. Each argument is split the way the shell
    splits it, its quotes removed for that reading (argument_commands: quotes and backslashes removed, a
    substitution span one word, split at separators, VAR= and wrappers dropped). A one-word argument is a program
    the argv words after it may be handed to (_judge): `$(which git)`, `` `which git` `` and `'$(which git)'` among
    them. In a longer argument, a line, a command whose program word the shell rewrites (`'$G branch -D zone/x'`,
    `'$(which git) branch -D zone/x'`) is judged by _judge with its segment's words, and so is one inside a
    substitution span of the argument. When a command of the line or of its spans runs a program outside
    _NOT_RUNNERS (git or another
    unlisted runner: `'true; git branch -D {}'`, `'unknownrunner $G update-ref ...'`), or a runner strip_prefix reads
    (`'env git ...'`, `'sh -c "git ..."'`), check_command judges the quote-stripped argument as a line (_refeed), its
    leading `+` or `!` dropped (argument_commands' ESCAPE), each `{...}` made INPUT and INPUT appended, so
    check_tool reaches this check again for a nested runner's words; for a one-word argument, check_command judges
    the inner command of each of its substitution spans (substitutions), each `{...}` made INPUT. In a re-feed whose
    argument holds no `{...}` the shell runs commands in (_GROUP), INPUT is not refused as a command word
    (check_command_word), except where it leads a segment with any other word after it (placeholder_program: the
    runner's `:::` words or stdin may supply a whole command line, as in `parallel '{} -D' ::: 'git branch zone/x'`,
    so that segment is refused as on any line). A re-feed whose argument holds one is judged with INPUT refused as
    a command word. A quote-stripped argument with no `$'` is cut at a `#` that starts a comment (a word start, no
    quote open): with a ` ; ` or newline after it, the whole argument is judged, its comments taken out (tokens()
    would read the rest as one comment); with neither, the whole argument when it holds a backslash, else, when
    tokens() cannot read it, the part before the `#`. Else one tokens() cannot read is data when it holds no ` ; `
    (no newline; a typed ` ; ` is judged too), which the shell fails to parse before it runs any of it; over several
    lines, the shell runs those before the quote that never closes, so that text is judged as a line and the tail is data (judged_part). Over-refuses
    a prose argument of another command that reads as such a line (a `--body` text whose later command writes a
    file outside the zone), and another command's two words the shell rewrites (`python3 x.py $A $B`: `$B` read as
    git's subcommand). Limits (Orc ruling #16236, fact 2035241d): code in another language is not judged (python -c,
    perl -e, node -e, osascript -e: runner_arguments leaves it out, and judges the interpreter's other arguments), nor
    are the arguments of codeteam-land and ccwuji (_MESSAGE_TAKERS; check_ccwuji judges ccwuji's verb and flags) and
    of `codeteam say` and `codeteam2 say` (_SAYERS), which are message text, nor are the contents of script files
    (sh do.sh, source x, . x, make -f, awk's -f, --file, -E, --exec, -W file= and -W exec=). awk's literal system(),
    `| getline`, and print and printf `>`, `>>`, `|` and `|&` targets are judged; one awk builds at run time, an
    option that loads code (-i, -l) and an `@` load or call are refused (awk_program). Inside an unlisted runner's
    argument, _FILLED makes a brace program INPUT before awk_program reads it (`parallel "awk '{system(...)}' f"`),
    so that program is judged as INPUT, not as awk."""
    if ctx.state.REFEED and words[0] == INPUT:
        placeholder_program(ctx, words[1:], INPUT)
    if cmd == "git" or cmd in _NOT_RUNNERS or _takes_message(cmd, words) or not lane_session(ctx):
        return
    if cmd in _AWKS:
        awk_program(ctx, words, cwd)
        return
    for word, after in runner_arguments(cmd, words):
        commands, inside = argument_commands(word)
        if len(commands) == 1 and len(commands[0][0].split()) == 1:
            _judge(ctx, commands[0][2][0] if commands[0][2] else "", after, cwd, envs)
            if _line_runs(ctx, inside, cwd, envs):
                for inner in substitutions(word):
                    _refeed(ctx, _FILLED.sub(INPUT, inner), inner, cwd)
        elif _line_runs(ctx, commands + inside, cwd, envs):
            raw = ESCAPE.sub("", word)
            line = judged_part(f"{_FILLED.sub(INPUT, raw)} {INPUT}", INPUT)
            if line is not None:
                _refeed(ctx, line, raw, cwd)

from functools import partial
from collections import ChainMap

from dan.hooks.words.folder_state import FolderState
from dan.hooks.words.folder_step import folder_step

from dan.hooks.harness_guard.inner_target import inner_target
from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.harness_guard.loop_readings import loop_readings
from dan.hooks.harness_guard.masked_substitutions import masked_substitutions
from dan.hooks.harness_guard.part_target import part_target
from dan.hooks.harness_guard.quoted_literal import quoted_literal
from dan.hooks.harness_guard.resolve import resolve
from dan.hooks.harness_guard.unquoted_value import unquoted_value
from dan.hooks.words.redirects import redirects
from dan.hooks.words.segments import segments
from dan.hooks.words.shell_value import shell_value


# The key a reading (loop_readings) carries its run's FolderState under: no shell name, so no binding or expansion
# meets it, and loop_readings and the assignments carry it to every reading a reading gives.
_STATE = " folder"
# The words that open a loop body, which `done` closes.
_LOOPS = {"for", "while", "until", "select"}


def bash_target(ctx, command, cwd, roots, start=None):
    """What the first part of `command` to write in the harness writes there (part_target), or None. Each part is
    judged in the folder folder_step gives it, with the variables the assignments and `export`s before it on the
    command line set (_exports) over `start` (what the command starts with: {} for a tool call's command); one on the
    far side of a `|` or `&`, which bash runs in a subshell, is carried too, which can only over-refuse. The parts are
    read from the command with its command substitutions masked (masked_substitutions) and its quoted characters
    protected (quoted_literal). After a `for` header each part is judged once per binding of its loop names
    (loop_readings) over those variables, each binding following its own cds, so `cd $f` in a loop body goes to each
    value of f in turn; a later assignment or export of a name ends its binding. A `cd $NAME` is expanded from those
    over the hook's environment, as each cd is reached. Each binding's cds start from the folder its loop's header
    ran in, which is where the shell runs only the first pass: so inside the body of a `for` loop whose header gave
    more than one binding (from its `do` to the `done` that closes it, loops nested in it included: _open), a cd to a
    relative dir (from its value or as written) goes to a folder that cannot be known, `$PWD/<dir>` (_repeated), as
    each pass after the first starts where the one before it ended; a cd to an absolute or `~` dir is placed. After
    that `done`, each binding goes on from the folder its own passes left it, a relative cd there is judged from
    that folder, and it cannot be known when a repeated body moved it. Then
    each substitution's inner command is judged as a command of its own (its own substitutions too), under `cwd`
    and `start` and under every folder and variables a part was judged with (inner_target)."""
    masked, inners = masked_substitutions(command)
    exported, readings = dict(start or {}), [{_STATE: FolderState(cwd)}]
    judged = [(cwd, dict(exported))]
    variables = ChainMap(exported, ctx.env)
    loops = []      # for each loop open at this part, whether its body runs more than once (_open)
    for _, words, sep in segments(quoted_literal(masked)):
        for reading in readings:
            view = {**exported, **{name: value for name, value in reading.items() if name != _STATE}}
            folder, reading[_STATE] = folder_step(reading[_STATE], words, sep, str(ctx.HOME),
                                                  partial(_repeated, ctx) if any(loops) else partial(resolve, ctx),
                                                  ChainMap(view, ctx.env))
            judged.append((folder, view))
            if hit := part_target(ctx, words, folder, roots, view):
                return hit
        before, readings = len(readings), loop_readings(words, readings, variables)
        loops = _open(words, loops, len(readings) > before)
        assigned = _exports(redirects(words)[0], variables)
        exported.update(assigned)
        readings = [{name: value for name, value in bound.items() if name not in assigned} for bound in readings]
    return inner_target(ctx, inners, judged, roots)


def _open(words, loops, repeats):
    """The loops open after the part `words`, given the `loops` open at it: a loop header (_LOOPS) opens one, which
    runs more than once when `repeats` (its `for` header gave more bindings than it was judged under; a `while`,
    `until` or `select` header gives none), and a `done` closes the innermost."""
    if words[:1] and words[0] in _LOOPS:
        return [*loops, repeats]
    return loops[:-1] if words[:1] == ["done"] else loops


def _repeated(ctx, p, cwd):
    """The folder a cd to `p` from `cwd` goes to in a pass of a loop run more than once: resolved when `p` is absolute
    or `~`, else `$PWD/p`, which unknown() never knows, since a pass after the first starts where the one before it
    ended, which the guard does not follow."""
    return resolve(ctx, p, cwd) if p.startswith(("/", "~")) else "$PWD/" + literal_text(p)


def _exports(words, variables):
    """The variables a part gives the parts after it: each of a part made only of NAME=VALUE words, which sets shell
    variables (carried as if exported: HOME already is, and for git's variables carrying one that is not can only
    over-refuse), and the NAME=VALUE words of an `export`, `declare -x` or `typeset -x` part (an `x` in any short
    option cluster, `-gx` included); {} for any other part. A NAME given without a value exports what the shell
    already holds, which the guard cannot see. Each VALUE is expanded from `variables` as it is recorded (_value);
    in a part made only of assignments each also sees the ones before it, as the shell assigns them in turn."""
    if assigned := _assignments(words, variables):
        return assigned
    if not _exporting(words):
        return {}
    pairs = (w.partition("=") for w in words[1:])
    return {name: _value(value, variables) for name, eq, value in pairs if eq and name.isidentifier()}


def _assignments(words, variables):
    """The NAME=VALUE pairs of a part made only of such words, expanded in turn; {} for any other part."""
    pairs = [w.partition("=") for w in words]
    if not all(eq and name.isidentifier() for name, eq, _ in pairs):
        return {}
    assigned = {}
    for name, _, value in pairs:
        assigned[name] = _value(value, ChainMap(assigned, variables))
    return assigned


def _value(value, variables):
    """`value` expanded from `variables` as an unquoted `$NAME` gives it (unquoted_value), or as written when
    shell_value cannot know it, so it stays unknown."""
    expanded = shell_value(value, variables)
    return value if expanded is None else unquoted_value(expanded)


def _exporting(words):
    """Whether `words` run `export`, or `declare`/`typeset` with an `x` among their options."""
    return words[:1] == ["export"] or (words[:1] in (["declare"], ["typeset"])
                                       and any("x" in w for w in words[1:] if w[:1] == "-"))

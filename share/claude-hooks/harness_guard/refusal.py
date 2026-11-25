import os
from collections import ChainMap

from harness_guard.config import HOME
from harness_guard.in_harness import in_harness
from harness_guard.literal_text import literal_text
from harness_guard.loop_readings import loop_readings
from harness_guard.part_target import part_target
from harness_guard.quoted_literal import quoted_literal
from harness_guard.resolve import resolve
from harness_guard.stand_ins import STAND_INS
from harness_guard.unquoted_value import unquoted_value
from part_folders import part_folders
from redirects import redirects
from segments import segments
from shell_value import shell_value


def refusal(tool, inp, cwd, roots):
    """What a tool call would change in the harness, as the refusal names it, or None. A path holding one of the
    guard's stand-ins (STAND_INS), which resolve() would read as the character it stands for, is refused unread."""
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        p = inp.get("file_path") or inp.get("notebook_path")
        unread = p and not set(STAND_INS.values()).isdisjoint(p)
        return f"{tool} of `{p}`" if p and (unread or in_harness(resolve(p, cwd), roots)) else None
    if tool == "Bash" and (hit := _bash_target(inp.get("command") or "", cwd, roots)):
        word, read = literal_text(hit[0]), hit[1]
        return (f"a command that writes and names `{word}`" if read else
                f"a command that writes where the guard cannot read `{word}`, so it may name the harness; write the "
                f"path out, or make the change with the Edit tool")
    return None


def _bash_target(command, cwd, roots):
    """What the first part of `command` to write in the harness writes there (part_target), or None. Each part is
    judged in the folder part_folders gives it, with the variables the assignments and `export`s before it on the command line set
    (_exports); one on the far side of a `|` or `&`, which bash runs in a subshell, is carried too, which can only
    over-refuse. A `cd $NAME` is expanded from those over the hook's environment, as each cd is reached. The parts
    are read from the command with its quoted characters protected (quoted_literal). After a `for` header each part
    is judged once per binding of its loop names (loop_readings) over those variables; a later assignment or export of
    a name ends its binding."""
    exported, readings = {}, [{}]
    variables = ChainMap(exported, os.environ)
    for _, words, folder in part_folders(segments(quoted_literal(command)), cwd, str(HOME), resolve, variables):
        if hit := next(filter(None, (part_target(words, folder, roots, {**exported, **bound}) for bound in readings)),
                       None):
            return hit
        readings = loop_readings(words, readings, variables)
        assigned = _exports(redirects(words)[0], variables)
        exported.update(assigned)
        readings = [{name: value for name, value in bound.items() if name not in assigned} for bound in readings]
    return None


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

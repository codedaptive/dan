from dan.hooks.words.runner_command import runner_command
from dan.hooks.words.wrapper_options import wrapper_options

XARGS_OPTIONS = (
    "ILnPsdEaJRS#",
    "iel",
    {"--null": "0", "--arg-file": "a", "--delimiter": "d", "--eof": "e", "--replace": "i", "--max-lines": "l",
     "--max-args": "n", "--open-tty": "o", "--interactive": "p", "--no-run-if-empty": "r", "--max-chars": "s",
     "--verbose": "t", "--show-limits": "!", "--exit": "x", "--max-procs": "P", "--process-slot-var": "#",
     "--version": "v", "--help": "h"},
)
INPUT = "$XARGS_INPUT"


def xargs_command(words):
    """The line xargs runs, from the words after `xargs` (runner_command: unknown for an option XARGS_OPTIONS does
    not name, or a command word starting with `-`): its options skipped, `echo` when none is named,
    and the stdin words xargs adds as INPUT: in place of the replacement string where -I, -i/--replace (`{}` when
    given no value) or BSD's -J names one, else appended."""
    i, opts = wrapper_options(words, 0, *XARGS_OPTIONS)
    command = words[i:] or ["echo"]
    repl = opts.get("J") or opts.get("I") or ("i" in opts and (opts["i"] or "{}"))
    return runner_command([w.replace(repl, INPUT) for w in command] if repl else [*command, INPUT], opts)

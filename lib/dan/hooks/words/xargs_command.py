from dan.hooks.words.runner_command import runner_command
from dan.hooks.words.wrapper_options import wrapper_options

# xargs's options that take an attached value or the next word (BSD's and GNU's short ones; "#" stands for GNU's
# --process-slot-var, which has no short form), and GNU's optional ones, which take only an attached value.
_VALUED = "ILnPsdEaJRS#"
_OPTIONAL = "iel"
# GNU xargs's long options and the letter each reads as (findutils' xargs.c); "!" for --show-limits, which has none.
_LONGS = {"--null": "0", "--arg-file": "a", "--delimiter": "d", "--eof": "e", "--replace": "i", "--max-lines": "l",
          "--max-args": "n", "--open-tty": "o", "--interactive": "p", "--no-run-if-empty": "r", "--max-chars": "s",
          "--verbose": "t", "--show-limits": "!", "--exit": "x", "--max-procs": "P", "--process-slot-var": "#",
          "--version": "v", "--help": "h"}
# The words xargs reads from stdin, unknown to the guard: one word holding `$`, which zone_ref and the git
# subcommand check take as unknown.
INPUT = "$XARGS_INPUT"


def xargs_command(words):
    """The line xargs runs, from the words after `xargs` (runner_command: unknown for an option _LONGS and the
    letters above do not name, or a command word starting with `-`): its options skipped, `echo` when none is named,
    and the stdin words xargs adds as INPUT: in place of the replacement string where -I, -i/--replace (`{}` when
    given no value) or BSD's -J names one, else appended."""
    i, opts = wrapper_options(words, 0, _VALUED, _OPTIONAL, _LONGS)
    command = words[i:] or ["echo"]
    repl = opts.get("J") or opts.get("I") or ("i" in opts and (opts["i"] or "{}"))
    return runner_command([w.replace(repl, INPUT) for w in command] if repl else [*command, INPUT], opts)

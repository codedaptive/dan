import itertools
import re

from dan.hooks.words.runner_command import RUNNER_COMMAND, runner_command
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.substitution_spans import substitution_spans
from dan.hooks.words.wrapper_options import wrapper_options

_VALUED = "jSaIdnNLPsECJ#"
_OPTIONAL = "eil"
_FLAGS = "0kquvtrxXmpghV"
_LONGS = {
    **dict.fromkeys((
        "--joblog", "--results", "--timeout", "--halt", "--halt-on-error", "--workdir", "--wd", "--block",
        "--block-size", "--rpl", "--tmpdir", "--retries", "--env", "--nice", "--delay", "--load", "--sshloginfile",
        "--slf", "--tagstring", "--header", "--memfree", "--termseq", "--basefile", "--bf", "--transferfile", "--tf",
        "--return", "--trc", "--ssh", "--sqlmaster", "--sqlworker", "--sqlandworker", "--id", "--semaphorename",
        "--semaphoretimeout", "--recstart", "--recend", "--seqreplace", "--arg-sep", "--group-by",
        "--arg-file-sep", "--limit", "--process-slot-var",
    ), "#"),
    **dict.fromkeys((
        "--tag", "--pipe", "--pipepart", "--pipe-part", "--dry-run", "--dryrun", "--progress", "--bar", "--eta",
        "--line-buffer", "--linebuffer", "--lb", "--shuf", "--will-cite", "--citation", "--files", "--nonall",
        "--onall", "--plus", "--cleanup", "--transfer", "--semaphore", "--fg", "--bg", "--round-robin", "--regexp",
        "--remove-rec-sep", "--skip-first-line", "--keep", "--compress", "--tty", "--silent", "--resume",
        "--resume-failed", "--retry-failed", "--joblog-append", "--no-notice", "--ctag", "--tee",
        "--number-of-cpus", "--number-of-cores", "--number-of-threads", "--number-of-sockets",
    ), "!"),
    "--jobs": "j", "--max-procs": "P", "--sshlogin": "S", "--arg-file": "a", "--delimiter": "d", "--max-args": "n",
    "--max-replace-args": "N", "--max-lines": "L", "--max-chars": "s", "--colsep": "C", "--profile": "J",
    "--eof": "e", "--replace": "i", "--null": "0", "--keep-order": "k", "--quote": "q", "--ungroup": "u",
    "--verbose": "v", "--group": "g", "--no-run-if-empty": "r", "--xargs": "X", "--interactive": "p",
    "--version": "V", "--help": "h",
}
_INPUTS = frozenset((":::", "::::", ":::+", "::::+"))
_INFO = frozenset("Vh")


def _holds_input(word, opts):
    """Whether word holds a replacement string: a `{...}` placeholder, or the one -I or -i names."""
    repl = opts.get("I") or opts.get("i")
    return bool(re.search(r"\{[^}]*\}", word) or (repl and repl in word))


def parallel_command(args: list[str], placeholder_refused: bool = True) -> list[str] | None:
    """The lines to judge for the command GNU parallel runs with its arguments args, its options read through
    wrapper_options with GNU parallel's table: its command line is the words after its options up to the first
    input marker (`:::`, `::::`, `:::+`, `::::+`), joined with spaces as parallel joins them for its shell. Returned
    are that line with each command substitution made one word (substitution_spans) and the inner line of each, so
    a substitution is judged as a line of its own and never as part of the line around it; [] for --version or
    --help alone. None when the guard cannot tell what runs, since parallel's inputs supply it: an option the table
    does not name or a command word starting with `-` (runner_command), no command words, or, with
    placeholder_refused, a command word (the line's first word after its VAR= and wrappers, strip_prefix) that holds a
    replacement string; without it such a line gives [],
    left to the lane's placeholder check (placeholder_program)."""
    i, opts = wrapper_options(args, 0, _VALUED, _OPTIONAL, _LONGS, _FLAGS)
    words = list(itertools.takewhile(lambda w: w not in _INPUTS, args[i:]))
    if not words and opts and set(opts) <= _INFO:
        return []
    line = runner_command(words, opts, " ".join)
    first = line.split()[:1]
    if line == RUNNER_COMMAND or not first:
        return None
    try:
        first = strip_prefix(line.split())[1][:1] or first
    except ValueError:
        pass
    if _holds_input(first[0], opts):
        return None if placeholder_refused else []
    text, inners = substitution_spans(line)
    return [text, *inners]

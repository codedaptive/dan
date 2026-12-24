import itertools
import re
import shlex

from dan.hooks.words.runner_command import RUNNER_COMMAND, runner_command
from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.runner_input_markers import RUNNER_INPUT_MARKERS
from dan.hooks.zone_guard.substitution_spans import substitution_spans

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
    **dict.fromkeys(("--pipe", "--pipepart", "--pipe-part"), "|"),
    **dict.fromkeys((
        "--tag", "--dry-run", "--dryrun", "--progress", "--bar", "--eta",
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
_INFO = frozenset("Vh")


def _holds_input(word, opts):
    """Whether word holds a replacement string: a `{...}` placeholder, or the one -I or -i names."""
    repl = opts.get("I") or opts.get("i")
    return bool(re.search(r"\{[^}]*\}", word) or (repl and repl in word))


def _appends_input(words, opts, has_marker):
    if "|" in opts and not has_marker:
        return False
    if opts.get("n") == "0" or opts.get("N") == "0":
        return False
    return not any(_holds_input(word, opts) for word in words)


def _trailing_words(group: list[str]) -> list[str]:
    if len(group) < 2 or group[0] not in (":::", ":::+"):
        return [INPUT]
    items = group[1:]
    if any(item in RUNNER_INPUT_MARKERS or "$" in item or "`" in item for item in items):
        return [INPUT]
    return [shlex.quote(item) for item in items]


def parallel_command(args: list[str], placeholder_refused: bool = True) -> list[str] | None:
    """The lines to judge for the command GNU parallel runs with its arguments args, its options read through
    wrapper_options with GNU parallel's table: its command line is the words after its options up to the first
    input marker (`:::`, `::::`, `:::+`, `::::+`), joined with spaces as parallel joins them for its shell. Returned
    are that line with each command substitution made one word (substitution_spans) and the inner line of each, so
    a substitution is judged as a line of its own and never as part of the line around it; [] for --version or
    --help alone. None when the guard cannot tell what runs, since parallel's inputs supply it: an option the table
    does not name or a command word starting with `-` (runner_command), no command words, or, with
    placeholder_refused, a first word of the line that holds a replacement string; without it such a line gives [],
    left to the lane's placeholder check (placeholder_program)."""
    i, opts = wrapper_options(args, 0, _VALUED, _OPTIONAL, _LONGS, _FLAGS)
    words = list(itertools.takewhile(lambda w: w not in RUNNER_INPUT_MARKERS, args[i:]))
    if not words and opts and set(opts) <= _INFO:
        return []
    line = runner_command(words, opts, " ".join)
    first = line.split()[:1]
    if line == RUNNER_COMMAND or not first:
        return None
    if _holds_input(first[0], opts):
        return None if placeholder_refused else []
    group = args[i + len(words):]
    lines = [line]
    if _appends_input(words, opts, has_marker=bool(group)):
        lines = [f"{line} {word}" for word in _trailing_words(group)]
    result = []
    for command in lines:
        text, inners = substitution_spans(command)
        result.extend((text, *inners))
    return result

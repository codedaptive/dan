import itertools
import re
import shlex

from dan.hooks.words.runner_command import RUNNER_COMMAND, runner_command
from dan.hooks.words.substitution_spans import substitution_spans
from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.parallel_no_value import PARALLEL_NO_VALUE
from dan.hooks.zone_guard.parallel_no_value_letters import PARALLEL_NO_VALUE_LETTERS
from dan.hooks.zone_guard.parallel_replacements import parallel_replacements
from dan.hooks.zone_guard.runner_input_markers import RUNNER_INPUT_MARKERS

_VALUED = "jSaIdnNLPsECJ#"
_OPTIONAL = "eil"
_FLAGS = PARALLEL_NO_VALUE_LETTERS
_LONGS = {
    **dict.fromkeys(PARALLEL_NO_VALUE, "!"),
    **dict.fromkeys((
        "--joblog", "--results", "--timeout", "--halt", "--halt-on-error", "--workdir", "--wd", "--block",
        "--block-size", "--rpl", "--tmpdir", "--retries", "--env", "--nice", "--delay", "--load", "--sshloginfile",
        "--slf", "--tagstring", "--header", "--memfree", "--termseq", "--basefile", "--bf", "--transferfile", "--tf",
        "--return", "--trc", "--ssh", "--sqlmaster", "--sqlworker", "--sqlandworker", "--id", "--semaphorename",
        "--semaphoretimeout", "--recstart", "--recend", "--seqreplace", "--arg-sep", "--group-by",
        "--arg-file-sep", "--limit", "--process-slot-var",
    ), "#"),
    **dict.fromkeys(("--pipe", "--pipepart", "--pipe-part"), "|"),
    "--jobs": "j", "--max-procs": "P", "--sshlogin": "S", "--arg-file": "a", "--delimiter": "d", "--max-args": "n",
    "--max-replace-args": "N", "--max-lines": "L", "--max-chars": "s", "--colsep": "C", "--profile": "J",
    "--eof": "e", "--replace": "i", "--null": "0", "--keep-order": "k", "--quote": "q", "--ungroup": "u",
    "--verbose": "v", "--group": "g", "--no-run-if-empty": "r", "--xargs": "X", "--interactive": "p",
    "--version": "V", "--help": "h",
}
_INFO = frozenset("Vh")
_BRACED = re.compile(r"\{[^}]*\}")


def _holds_input(line, replacements):
    """Whether the template uses a standard, --plus, Perl, -I, -i or --rpl replacement, not just any brace pair."""
    return replacements.search(line) is not None


def _filled(line, replacements):
    """Fill all replacements, including --plus, --rpl and multiword Perl spans, and keep their inner commands."""
    inners = []

    def fill(match):
        inners.extend(substitution_spans(match.group())[1])
        return INPUT

    return replacements.sub(fill, line), inners


def _appends_input(line, opts, has_marker, replacements):
    """Append input unless --pipe has no input marker, -n or -N is zero, or the template uses a replacement."""
    if "|" in opts and not has_marker:
        return False
    if opts.get("n") == "0" or opts.get("N") == "0":
        return False
    return not _holds_input(line, replacements)


def _trailing_words(group: list[str]) -> list[str]:
    if len(group) < 2 or group[0] not in (":::", ":::+"):
        return [INPUT]
    items = group[1:]
    if any(item in RUNNER_INPUT_MARKERS or "$" in item or "`" in item for item in items):
        return [INPUT]
    return [shlex.quote(item) for item in items]


def _template_lines(line, filled, group, placeholder_refused, append):
    parts = filled.split()
    if line == RUNNER_COMMAND or not parts:
        return None
    if placeholder_refused and ((filled != line and INPUT in parts[0]) or _BRACED.search(parts[0])):
        return None
    if set(parts) == {INPUT}:
        return []
    if append:
        return [f"{filled} {word}" for word in _trailing_words(group)]
    return [filled]


def parallel_command(args: list[str], placeholder_refused: bool = True) -> list[str] | None:
    """The lines to judge for the command GNU parallel runs with its arguments args, its options read through
    wrapper_options with GNU parallel's table: its command line is the words after its options up to the first
    input marker (`:::`, `::::`, `:::+`, `::::+`), joined with spaces as parallel joins them for its shell.
    Every possible replacement becomes INPUT, including --plus forms, --rpl tags and multiword Perl spans.
    Only replacements enabled by the given options suppress the usual input append.
    Each command substitution becomes one word and its inner line is returned separately (substitution_spans),
    followed by the inner lines from inside replacement strings. Return None for an unread Perl body or tag,
    an unknown option, a command word starting with `-`, no command words or, with placeholder_refused, a
    replacement string or a `{...}` pair in the first word. Return [] for --version or --help alone; only the
    inner lines when only INPUT words remain and the first word was not refused."""
    i, opts = wrapper_options(args, 0, _VALUED, _OPTIONAL, _LONGS, _FLAGS)
    words = list(itertools.takewhile(lambda w: w not in RUNNER_INPUT_MARKERS, args[i:]))
    if not words and opts and set(opts) <= _INFO:
        return []
    line = runner_command(words, opts, " ".join)
    replacements = parallel_replacements(line, args[:i], _LONGS, _VALUED, _OPTIONAL, opts.get("I") or opts.get("i"))
    if replacements is None:
        return None
    possible, certain = replacements
    filled, hidden = _filled(line, possible)
    group = args[i + len(words):]
    lines = _template_lines(line, filled, group, placeholder_refused, _appends_input(line, opts, bool(group), certain))
    if lines is None:
        return None
    result = []
    for command in lines:
        text, inners = substitution_spans(command)
        result.extend((text, *inners))
    return result + hidden

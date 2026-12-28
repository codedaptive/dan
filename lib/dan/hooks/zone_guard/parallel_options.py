from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.zone_guard.parallel_no_value import PARALLEL_NO_VALUE
from dan.hooks.zone_guard.parallel_no_value_letters import PARALLEL_NO_VALUE_LETTERS
from dan.hooks.zone_guard.segment_prefix import UNREAD_EXPORT

VALUED = "jSaIdnNLPsECJ#"
OPTIONAL = "eil"
LONGS = {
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


def parallel_options(args: list[str], session: dict[str, str], envs: dict[str, str],
                     program: str = "parallel") -> tuple[int, dict[str | None, str]]:
    env = {**session, **envs}
    for name in ("PARALLEL", "PARALLEL_HOME", "PARALLEL_SHELL"):
        if env.get(name):
            deny(f"{PKG_ROUTE}`{program}` with `{name}` set: the guard cannot read the options GNU parallel takes "
                 f"from it; run `{program}` without `{name}`")
    if "HOME" in envs:
        deny(f"{PKG_ROUTE}`{program}` with `HOME` set: the guard cannot read the profile GNU parallel takes "
             f"from `$HOME/.parallel`; run `{program}` without `HOME`")
    if UNREAD_EXPORT in envs:
        deny(f"{PKG_ROUTE}`{program}` after an export name the guard cannot read: it cannot tell whether "
             f"`{program}` inherits `PARALLEL`; write the export names out literally")
    i, opts = wrapper_options(args, 0, VALUED, OPTIONAL, LONGS, PARALLEL_NO_VALUE_LETTERS)
    if "J" in opts:
        deny(f"{PKG_ROUTE}`{program}` with `-J`/`--profile`: the guard cannot read the options GNU parallel "
             "takes from a profile file; give the options on the line")
    return i, opts

from dan.hooks.zone_guard.config_words import config_words

_NOT_SET = {f"--{name}" for name in """
get get-all get-regexp get-urlmatch get-color get-colorbool unset unset-all rename-section remove-section list edit
""".split()}


def config_set(rest: list[str]) -> tuple[str, str] | None:
    """The key `git config` with the words `rest` sets and its value, as (KEY, VALUE) with KEY as written, else None:
    `git config [options] KEY VALUE` (any scope, --file, --add or --replace-all) or `git config set [options] KEY
    VALUE`. The word after KEY is the value even when it starts with `-`. A read or removal (--get, --unset, ...
    before KEY) sets nothing."""
    for end in range(1, len(rest)):
        opts, names = config_words(rest[:end])
        if names and names != ["set"]:
            return None if opts & _NOT_SET else (names[-1], rest[end])
    return None

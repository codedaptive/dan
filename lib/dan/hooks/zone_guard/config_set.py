from dan.hooks.zone_guard.config_words import config_words

_NOT_SET = {f"--{name}" for name in """
get get-all get-regexp get-urlmatch get-color get-colorbool unset unset-all rename-section remove-section list edit
""".split()}


def config_set(rest: list[str]) -> tuple[str, str] | None:
    """The key `git config` with the words `rest` sets and its value, as (KEY, VALUE) with KEY as written, else None:
    `git config [options] KEY VALUE` (any scope, --file, --add or --replace-all) or `git config set [options] KEY
    VALUE`. A read or removal (--get, --unset, ...) sets nothing."""
    opts, names = config_words(rest)
    if opts & _NOT_SET:
        return None
    if names[:1] == ["set"]:
        names = names[1:]
    return (names[0], names[1]) if len(names) >= 2 else None

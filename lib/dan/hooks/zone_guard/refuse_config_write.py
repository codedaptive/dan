from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.config_words import config_words

CONFIG_WRITE_REFUSAL = ("git config write outside the clone: no seat may change git config outside its own clone "
                        "(ruling R-1); use git config --local KEY VALUE in your clone")

_EXTERNAL = {"--global", "--system", "--file", "f"}
_PREFIX = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG"}
_READ = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--get-color", "--get-colorbool", "--list", "l"}
_WRITE = {"--add", "--replace-all", "--unset", "--unset-all", "--rename-section", "--remove-section", "--edit", "e"}


def _read(opts, names):
    if opts & _WRITE or names[:1] == ["edit"]:
        return False
    if opts & _READ or names[:1] in (["get"], ["list"]):
        return True
    return len(names) == 1 and "." in names[0]


def refuse_config_write(sub: str, rest: list[str], envs: dict[str, str]) -> None:
    if sub != "config":
        return
    opts, names = config_words(rest)
    if not (opts & _EXTERNAL or _PREFIX.intersection(envs)):
        return
    if not _read(opts, names):
        deny(CONFIG_WRITE_REFUSAL)

import os

from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.zone_guard.package_words import package_words

_LAUNCHERS = ("npx", "pnpx", "bunx")
_VALUED = {**dict.fromkeys(("npm", "npx"), "pcwC#"), "pnpm": "CF#", **dict.fromkeys(("yarn", "yarnpkg"), "#")}
_LONGS = {
    "--call": "c", "--shell-mode": "c",
    **dict.fromkeys(("--package", "--workspace", "--prefix", "--dir", "--cwd", "--filter", "--registry", "--cache",
                     "--userconfig", "--loglevel"), "#"),
}


def _exec_index(manager, words):
    if manager in _LAUNCHERS:
        return 0
    name = "x" if manager == "bun" else "exec"
    return next((i for i, word in enumerate(words)
                 if word == name and word in package_words(words[:i + 1])[3]), None)


def package_exec_command(words: list[str]) -> list[str]:
    """The command words a package manager's line `words` runs: those after the options of npm, pnpm, yarn or yarnpkg
    exec, of bun x, or of npx, pnpx or bunx. A -c, --call or --shell-mode line is returned under sh -c. Empty when
    the line runs none."""
    manager = os.path.basename(words[0])
    index = _exec_index(manager, words)
    if index is None:
        return []
    valued = _VALUED.get(manager, "p#")
    before = wrapper_options(words[:index], 1, valued, longs=_LONGS)[1]
    end, after = wrapper_options(words, index + 1, valued, longs=_LONGS)
    line = (before | after).get("c")
    return words[end:] if line is None else ["sh", "-c", " ".join([line, *words[end:]])]

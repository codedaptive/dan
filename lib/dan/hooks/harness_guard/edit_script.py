import os

from dan.hooks.harness_guard.command_start import command_start
from dan.hooks.words.long_option import long_option

_SED_LONG_NAMES = frozenset({
    "quiet", "silent", "debug", "binary", "follow-symlinks", "in-place", "null-data", "zero-terminated",
    "posix", "regexp-extended", "separate", "sandbox", "unbuffered", "help", "version", "expression", "file",
    "line-length",
})


def edit_script(plain: list[str]) -> tuple[bool, set[int]]:
    """For the sed or perl that `plain` runs (its command word's basename, after any leading shell keywords,
    command_start): whether it edits its files in place, and the indexes in `plain` of the words that are its script
    (or the suffix of its backups), never a file it writes. (False, set()) for any other program. sed (_sed) and perl
    (_perl) read their options as their manuals say."""
    start = command_start(plain)
    reader = {"sed": _sed, "perl": _perl}.get(os.path.basename(plain[start]) if start < len(plain) else "")
    if reader is None:
        return False, set()
    in_place, scripts = reader(plain[start:])
    return in_place, {start + i for i in scripts}


def _sed_option(word, following):
    if word.startswith("--"):
        name, eq, _ = word[2:].partition("=")
        option = long_option(name, _SED_LONG_NAMES)
        return option, not eq and option in ("expression", "file", "line-length")
    for k in range(1, len(word)):
        last = k == len(word) - 1
        if word[k] == "i":
            return "in-place", last and following == [""]
        if word[k] in "ef":
            return {"e": "expression", "f": "file"}[word[k]], last
    return None, False


def _sed(plain):
    """sed edits in place given an `i` in any short-option cluster (-i, -Ei, -ni, -i.bak: the rest of the cluster is
    its suffix) or --in-place[=SUF]. Its script is each -e/--expression and -f/--file value (glued, or the next word;
    an `e` or `f` in a cluster takes the rest of it, or the next word when it ends the cluster), else the first word
    that is no option (GNU sed reads options anywhere before `--`). An empty word right after a cluster ending in
    `i` is BSD sed's empty suffix. Long options are read by unambiguous prefix."""
    in_place, skipped, named, loose, i = False, set(), False, [], 1
    while i < len(plain):
        word = plain[i]
        if word == "--":
            loose += range(i + 1, len(plain))
            break
        if not word.startswith("-") or word == "-":
            loose.append(i)
            i += 1
            continue
        option, takes_next = _sed_option(word, plain[i + 1:i + 2])
        i += takes_next
        if option == "in-place":
            in_place = True
            if takes_next:
                skipped.add(i)
        elif option in ("expression", "file"):
            named = True
            skipped.add(i)
        i += 1
    if not named and loose:
        skipped.add(loose[0])
    return in_place, skipped


def _perl(plain):
    """perl edits in place given an `i` in an option cluster (-i, -pi, -pi.bak: the rest of the cluster is its
    suffix). Its options end at `--` or the first word that is no option. Scanning a cluster, `i`, `I`, `M`, `m`, `x`,
    `d` and `D` take the rest of it; `e` or `E` take the rest, or the next word when they end the cluster, as a line
    of its script. With no -e or -E, the first word after the options is its script (the program file)."""
    in_place, skipped, named, i = False, set(), False, 1
    while i < len(plain) and plain[i].startswith("-") and plain[i] != "-":
        word = plain[i]
        i += 1
        if word == "--":
            break
        for k in range(1, len(word)):
            if word[k] == "i":
                in_place = True
            if word[k] in "iIMmxdD":
                break
            if word[k] in "eE":
                named = True
                last = k == len(word) - 1
                skipped.add(i - 1 + last)
                i += last
                break
    if not named and i < len(plain):
        skipped.add(i)
    return in_place, skipped

import re

from dan.hooks.harness_guard.edit_script import edit_script

_SED_OPTION = re.compile(r"^(?:--expression=|-[^-efi]*e)")
_OPTION = re.compile(r"-(?!-?$)")
_LANGUAGES = tuple((re.compile(name), re.compile(option), valued, ends) for name, option, valued, ends in (
    (r"python(3(\.\d+)?)?|pypy.*", r"-[bBdEiIOPqsSuvx]*[cm]", {"-W", "-X"}, True),
    (r"node|nodejs", r"--(eval|print)(=|$)|-pe|-[ep]", {"-r", "--require", "--import", "-C", "--conditions"}, False),
    (r"perl", r"-[0-9aclnpsStTuUwWX]*[eE]", {"-I"}, False),
    (r"ruby", r"-[0-9alnpsSvwW]*e", {"-C", "-E", "-I", "-r"}, False),
    (r"osascript", r"-e", {"-l", "-s"}, False),
    (r"lua", r"-e", {"-l"}, False),
    (r"Rscript", r"-e", set(), False),
    (r"php", r"-r", {"-c", "-d"}, True),
))
_SAYERS = frozenset(("codeteam", "codeteam2"))


def _code_index(option, words, k):
    """The index of the code that words[k] gives, which `option` matched: k when the word holds it (`-cCODE`,
    `--eval=CODE`) or when it is node's -p with an option after it (`-p -e CODE`), else the next word's."""
    if option.end() < len(words[k]):
        return k
    if option[0] in ("-p", "--print") and words[k + 1:] and words[k + 1].startswith("-"):
        return k
    return k + 1


def _code_words(cmd, words):
    """The indexes in `words` of the code another language's interpreter `cmd` is given (_LANGUAGES: its name, its code
    option, last in a cluster too (`perl -ne CODE`), its options whose value is the next word, and whether its code
    ends its options). Only the interpreter's own options are read: they end at its first other word, `-`, `--` or
    python's -m, and what follows is the script's or the code's arguments. Empty for any other command."""
    found, k = set(), 1
    for _, code, valued, ends in (language for language in _LANGUAGES if language[0].fullmatch(cmd)):
        while k < len(words) and _OPTION.match(words[k]):
            option = code.match(words[k])
            if option:
                if option[0].endswith("m"):
                    break
                k = _code_index(option, words, k)
                found.add(k)
                if ends:
                    break
            elif words[k] in valued:
                k += 1
            k += 1
    return found


def _sed_scripts(cmd, words):
    """The indexes in `words` of the script words (edit_script) of a sed `cmd` that hold no `e` past the option they
    are glued to: sed's `e` command and flag run a command, and any `e` letter counts, since sed's commands are not
    parsed. Empty for any other command."""
    if cmd not in ("sed", "gsed"):
        return set()
    _, scripts = edit_script(["sed", *words[1:]])
    return {k for k in scripts if k < len(words) and "e" not in _SED_OPTION.sub("", words[k], count=1)}


def _closing(words, k):
    """The index of the last word of the backtick span opened in words[k] (an odd number of backticks in it): the
    next word with an odd number, which closes it; k when words[k] opens none or none closes it."""
    if words[k].count("`") % 2 == 0:
        return k
    return next((j for j in range(k + 1, len(words)) if words[j].count("`") % 2), k)


def _said(cmd, words):
    """The words of a say (_SAYERS) from `say` to its TO word, every --no-wake dropped; `words` for any other
    command."""
    said = [w for w in words if w != "--no-wake"]
    return said[1:7] if cmd in _SAYERS and said[1:2] == ["say"] else words


def runner_arguments(cmd, words):
    """The (argument, words after it) pairs of the command `words` (its basename `cmd`) that it may run, for
    inner_git. rg runs only its --pre value (`--pre X` or `--pre=X`); --pre-glob's value names files. The code
    argument of another language's interpreter (_code_words: `python3 -c CODE`, `perl -e CODE`) is data and is left
    out; its other arguments are not. So is a sed script that runs no command (_sed_scripts). Of a say
    (_said), every --no-wake dropped, only the manifest, channel, sender, TYPE and TO words are arguments: `say` and
    the message body, the seventh argument on, are in no pair and in no words after one. Any other command may run
    each of its arguments, a backtick span the tokenizer split across words (`` `which git` ``) taken as one argument,
    its words joined, with the words after its closing backtick."""
    if cmd == "rg":
        pairs = [(words[k + 1], words[k + 2:]) for k in range(len(words) - 1) if words[k] == "--pre"]
        return pairs + [(w.removeprefix("--pre="), words[k + 1:]) for k, w in enumerate(words) if w.startswith("--pre=")]
    words = _said(cmd, words)
    code, pairs, k = _code_words(cmd, words) | _sed_scripts(cmd, words), [], 1
    while k < len(words):
        if k in code:
            k += 1
            continue
        end = _closing(words, k)
        pairs.append((" ".join(words[k:end + 1]), words[end + 1:]))
        k = end + 1
    return pairs

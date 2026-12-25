from dan.hooks.words.deny import deny

# The gawk options that load or include code (--include, --load and their -W forms), without their `--`.
_LOADS = ("include", "load")
# The short-option letters that take a value and are not themselves refused (F, v, f, e, W; i and l are refused,
# and E, a program file, is not read here): the letters after the first of them in a word are its value.
_VALUED = "FvfeW"


def _refuse(word):
    deny(f"awk `{word}`: code awk loads or calls by name, which the guard cannot judge; write the awk program inline")


def _short(word, nxt):
    """Refuses the short-option word `word` (`nxt` the word after it) when its option letters, up to the first that
    takes a value, include i or l (-i, -bi, -iinplace), or when that letter is W and its value (attached, else
    `nxt`) names, before any `=`, a nonempty prefix of include or load."""
    letters = word[1:]
    stop = next((k for k, c in enumerate(letters) if c in _VALUED), len(letters))
    if {"i", "l"} & set(letters[:stop]):
        _refuse(word)
    if letters[stop:stop + 1] == "W":
        attached = letters[stop + 1:]
        name = (attached or nxt).partition("=")[0]
        if name and any(o.startswith(name) for o in _LOADS):
            _refuse(word if attached else f"{word} {nxt}")


def awk_loads(args):
    """Refuses each word of awk's arguments `args`, up to a `--`, that may be a gawk option loading or including code:
    a long option whose name (before `=`), at least one letter after its `--`, is a prefix of --include or --load
    (gawk takes an unambiguous prefix as the option), and the short and -W forms _short reads. Any word may be an
    option: which awk runs, and so which words are its options, is not known."""
    for k, word in enumerate(args):
        if word == "--":
            return
        name = word.partition("=")[0]
        if word.startswith("--"):
            if len(name) > 2 and any(f"--{o}".startswith(name) for o in _LOADS):
                _refuse(word)
        elif word.startswith("-") and len(word) > 1:
            _short(word, " ".join(args[k + 1:k + 2]))

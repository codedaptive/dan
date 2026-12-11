"""key_short: a counted whole-run key as `zone-tool grant` takes it, without `one` and its `owns=` word."""


def key_short(key: str) -> str:
    """The key's words after `one`, without its `owns=` word (`cmd=` stays), single-spaced: "one . owns=a:b env:X=1" is ". env:X=1"."""
    return " ".join(w for w in key.split()[1:] if not w.startswith("owns="))

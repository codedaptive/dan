from dan.hooks.words.strip_prefix import strip_prefix

_SPACED = "a b"


def empty_su_split(split: str | None, prefix: list[str]) -> bool:
    """Whether the empty line `split` strip_prefix read from the words `prefix` is a sudo or doas shell (-s, -i) given
    no command, which reads its commands from stdin; not the empty line of a runner behind sudo that has none to
    show (`sudo sh x.sh`, `sudo flock f`). strip_prefix gives a " shell" line only for the words such a shell is
    handed, when one needs quoting, so `prefix` is read again with _SPACED after it: twice, as a last option that
    takes a value takes the first."""
    return split == "" and " shell" in strip_prefix([*prefix, _SPACED, _SPACED])[0]

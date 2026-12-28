from dan.hooks.words.split_assignment import split_assignment


_DECLARATIONS = ("export", "declare", "typeset", "local", "readonly", "vared", "integer", "float")


def _exports(command: str, args: list[str]) -> bool:
    return command == "export" or (command in ("declare", "typeset") and any("x" in a for a in args if a[:1] == "-"))


def declared_pairs(words: list[str], *, exporting: bool = False) -> list[tuple[str, str, str]] | None:
    """The (name, "=" or "", value) of each word after the shell's declaration command words[0] (export, declare,
    readonly, ...), its options among them; None when words[0] is none, or with `exporting` when it does not export
    (export, or declare or typeset with -x)."""
    if not words or words[0] not in _DECLARATIONS or (exporting and not _exports(words[0], words[1:])):
        return None
    return [split_assignment(word) for word in words[1:]]

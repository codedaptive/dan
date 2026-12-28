from dan.hooks.words.long_option import long_option
from dan.hooks.words.short_value import short_value


class WriteArguments:
    def __init__(self, args: list[str], letters: str, valued: dict[str, str],
                 flags: dict[str, str] | None = None) -> None:
        self.operands: list[str] = []
        self.flags: set[str] = set()
        self.values: dict[str, list[str]] = {}
        words = iter(args)
        for word in words:
            if word == "--":
                self.operands.extend(words)
                break
            if word == "-" or not word.startswith("-"):
                self.operands.append(word)
                continue
            if word.startswith("--"):
                key, value = self._long(word, valued, flags or {})
            else:
                key, value = short_value(word, letters)
                self.flags.update(word[1:].partition(key)[0] if key else word[1:])
            if key:
                self.values.setdefault(key, []).append(next(words, "") if value is None else value)

    def _long(self, word, valued, flags):
        name, eq, value = word.partition("=")
        option = long_option(name, valued.keys() | flags.keys())
        if option in flags:
            self.flags.add(flags[option])
        return valued.get(option), value if eq else None

from dan.hooks.words.short_value import short_value


def scp_operands(args: list[str]) -> tuple[list[str], bool]:
    operands = []
    recursive = False
    words = iter(args)
    for word in words:
        if word == "--":
            operands.extend(words)
            break
        if word == "-" or not word.startswith("-"):
            operands.append(word)
            continue
        letter, value = short_value(word, "cDFiJloPSX")
        flags = word.partition(letter)[0] if letter else word
        if "r" in flags:
            recursive = True
        if letter and value is None:
            next(words, None)
    return operands, recursive

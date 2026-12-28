from dan.hooks.words.shell_reader import ShellReader


def _glued(char: str) -> bool:
    return not char.isspace() and char not in ";&|<>()`"


def glob_group(line: str) -> bool:
    masked = " " + ShellReader.PIECE.sub("x", ShellReader.lines(line)) + " "
    stack: list[tuple[str, bool]] = []
    for i, char in enumerate(masked):
        if char == "(":
            stack.append((masked[i - 1], False))
            continue
        if not stack:
            continue
        if char == "|":
            stack[-1] = (stack[-1][0], True)
        elif char == ")":
            before, has_pipe = stack.pop()
            if before in "$<>=":
                continue
            if _glued(masked[i + 1]) or (has_pipe and _glued(before)):
                return True
    return False

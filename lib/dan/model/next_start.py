"""The first start at or after a position, looking from an index on; the text's length when there is none."""


def next_start(text: str, starts: list[int], index: int, position: int) -> int:
    while index < len(starts) and starts[index] < position:
        index += 1
    return starts[index] if index < len(starts) else len(text)

from typing import NamedTuple


class Runner(NamedTuple):
    """How a runner reads its words: how many come before its program (-1: none of its words is one), whether the
    word after them is a program slot, and its short options that take no value."""
    leading: int
    program_slot: bool = False
    flag_letters: str = ""

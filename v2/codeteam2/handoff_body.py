from argparse import Namespace
from typing import TextIO


def handoff_body(a: Namespace, stdin: TextIO) -> None:
    if a.cmd == "handoff" and a.read is None:
        a.text = stdin.read()

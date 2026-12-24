import sys
from typing import TextIO

from dan.paths.program_name import program_name


def exit_unless_filed(command: str, noun: str, result: object, stderr: TextIO) -> None:
    if result is True:
        return
    name = program_name(f"codeteam-{command}")
    detail = getattr(result, "text", None)
    if getattr(result, "settled", False):
        print(f"{name}: filed; older entry retired per read-back: {detail}", file=stderr)
        return
    if getattr(result, "filed", False):
        sys.exit(f"{name}: filed, but older entries were not retired: {detail}")
    message = f"{name}: moot did not confirm the {noun} was filed"
    sys.exit(f"{message}: {detail}" if detail else message)

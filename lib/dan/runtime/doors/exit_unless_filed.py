import sys


def exit_unless_filed(command: str, noun: str, result: object) -> None:
    if result is True:
        return
    detail = getattr(result, "text", None)
    if getattr(result, "filed", False):
        sys.exit(f"codeteam {command}: filed, but older entries were not retired: {detail}")
    message = f"codeteam {command}: moot did not confirm the {noun} was filed"
    sys.exit(f"{message}: {detail}" if detail else message)

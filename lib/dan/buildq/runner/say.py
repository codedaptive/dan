import sys


def say(text: str) -> None:
    try:
        stream = sys.stderr
        stream.write(text + "\n")
        stream.flush()
    except (OSError, ValueError):
        pass

# _line_end: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def _line_end(text: str, i: int) -> int:
    end = text.find("\n", i)
    return len(text) if end < 0 else end

"""Python tracebacks and path:line[:column] frames from pytest, Rust and Swift."""
import re

FRAME = re.compile(r'File "(?P<py>[^"]+)", line (?P<pyline>\d+)'
                   r'|(?<![\w./-])(?P<path>[\w./-]+\.\w+):(?P<line>\d+)(?::\d+)?')


def failure_frames(text: str) -> list[tuple[str, int]]:
    """Raw path and line pairs in first appearance order, before repository filtering."""
    frames = {}
    for match in FRAME.finditer(text):
        raw, line = (match["py"], match["pyline"]) if match["py"] else (match["path"], match["line"])
        frames[raw, int(line)] = None
    return list(frames)

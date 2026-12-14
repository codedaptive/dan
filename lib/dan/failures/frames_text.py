"""The frames of a failure as text: frames are [path, line] pairs, line None meaning the file only; each is shown as
"path:line" or "path", joined with ", "."""


def frames_text(frames: list[list]) -> str:
    return ", ".join(path if line is None else f"{path}:{line}" for path, line in frames)

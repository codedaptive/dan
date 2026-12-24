import os

from dan.ports.files import Files


def kernel_path(files: Files, path: str, cwd: str, *, keep_last: bool = False) -> str:
    joined = path if os.path.isabs(path) else os.path.join(cwd, path)
    if keep_last:
        name = os.path.basename(joined)
        if name not in ("", ".", ".."):
            return os.path.join(files.realpath(os.path.dirname(joined)), name)
    return files.realpath(joined)

import os
from pathlib import Path


def whole_set_in_request(root: Path, *, ports) -> bool:
    return os.sep + "wo" + os.sep in str(ports.files.resolve(root)) + os.sep

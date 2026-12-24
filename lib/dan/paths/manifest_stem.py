import os


def manifest_stem(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]

_HEADERS = ("*** Add File: ", "*** Update File: ", "*** Delete File: ", "*** Move to: ")


def patch_paths(patch: str) -> list[str]:
    """The paths an apply_patch text names on its file headers, in order, each once."""
    paths: list[str] = []
    for raw in patch.split("\n"):
        line = raw.strip()
        for header in _HEADERS:
            if line.startswith(header):
                path = line.removeprefix(header).strip()
                if path and path not in paths:
                    paths.append(path)
    return paths

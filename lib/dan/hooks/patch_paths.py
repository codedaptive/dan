_HEADERS = ("*** Add File: ", "*** Update File: ", "*** Delete File: ", "*** Move to: ")


def patch_paths(patch: str) -> list[str]:
    """The paths an apply_patch text names on its file headers, in order, each once."""
    paths: list[str] = []
    for line in patch.splitlines():
        for header in _HEADERS:
            if line.startswith(header):
                path = line[len(header):].strip()
                if path and path not in paths:
                    paths.append(path)
    return paths

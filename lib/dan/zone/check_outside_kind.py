from dan.zone.storage import is_dir


def check_outside_kind(path, rel, norm, group, py_tests, *, ports):
    folder = is_dir(path, ports=ports)
    kind = ports.rules.folder_kind(f"{norm}/x" if folder else norm)
    if not kind or kind == group:
        return None
    return [(t, kind) for t in (py_tests(path, rel, ports=ports) if folder else [rel])]

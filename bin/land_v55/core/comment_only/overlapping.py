# overlapping: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def overlapping(zone_dirs: dict[str, list[str]], landings: Iterable[tuple[str, list[str]]],
                zones: Iterable[str], doc_suffixes: Iterable[str]) -> list[str]:
    hits = []
    for wo, files in landings:
        code = [f for f in files if not f.endswith(tuple(doc_suffixes))]
        if wo not in hits and any(touches_zone(zone_dirs, code, z) for z in zones):
            hits.append(wo)
    return hits

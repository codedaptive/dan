from dan.runtime.is_zone_head import is_zone_head


def _refs(lines: list[str]) -> dict[str, str]:
    refs = {}
    for line in lines:
        sha, ref = line.split()
        if ref.startswith("refs/backup/") and not ref.endswith("^{}"):
            refs[ref] = sha
    return refs


def sweep_plan(origin_lines: list[str], private_lines: list[str]) -> tuple[list[str], dict[str, str]]:
    private = _refs(private_lines)
    delete = []
    kept = {}
    for ref, sha in sorted(_refs(origin_lines).items()):
        if is_zone_head(ref.removeprefix("refs/backup/")):
            continue
        if private.get(ref) == sha:
            delete.append(ref)
        else:
            kept[ref] = "differs" if ref in private else "missing"
    return delete, kept

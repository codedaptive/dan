# api_classify: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

DECL = {
    ".swift": re.compile(r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:public|open)\s+(?:(?:final|static|class|override|mutating|nonmutating|convenience|required|indirect|nonisolated|dynamic|lazy|weak|unowned)\s+)*"
                         r"(func|var|let|class|struct|enum|protocol|typealias|actor|init|subscript|case)\b\s*([A-Za-z_][A-Za-z0-9_]*)?"),
    ".rs": re.compile(r"^\s*pub\s+(?:(?:async|const|unsafe|extern\s+\"[^\"]*\")\s+)*(fn|struct|enum|trait|type|const|static|mod|union)\s+([A-Za-z_][A-Za-z0-9_]*)"),
}


def _decls(lines, ext):
    rx = DECL.get(ext)
    out = []
    for ln in lines:
        m = rx.match(ln) if rx else None
        if m:
            out.append((m.group(1), m.group(2) or m.group(1), ln.strip()))
    return out


def _diff_lines(diff: str) -> tuple[dict, dict]:
    """({file: removed lines}, {file: added lines}) of a `git diff -U0`."""
    cur, minus, plus = None, {}, {}
    for line in diff.splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("--- "):
            pass
        elif cur and line.startswith("-") and not line.startswith("---"):
            minus.setdefault(cur, []).append(line[1:])
        elif cur and line.startswith("+") and not line.startswith("+++"):
            plus.setdefault(cur, []).append(line[1:])
    return minus, plus


def api_classify(team: Team, zone: str, diff: str, exists_in_zone: Callable[[str, str], bool],
                 base_has: Callable[[str, str], bool]) -> dict:
    """{"removed": [...], "changed": [...], "added": [...]} of the public declarations a `git diff -U0` changes in the
    zone's own non-test files. exists_in_zone(kind, name) says whether the zone still declares it after the change,
    base_has(kind, name) whether it did before; api_delta answers them from a work order's tree, api_range_delta
    from two commits."""
    minus, plus = _diff_lines(diff)
    zone_dirs = team.zones.get(zone, ["."])
    removed, added, changed = [], [], []
    for f in sorted(set(minus) | set(plus)):
        ext = os.path.splitext(f)[1]
        if ext not in DECL or not any(d in (".", "") or f.startswith(d + "/") for d in zone_dirs) \
                or any(m in f for m in TEST_MARKS):
            continue
        gone = {(k, n): t for k, n, t in _decls(minus.get(f, []), ext)}
        new = {(k, n): t for k, n, t in _decls(plus.get(f, []), ext)}
        for (k, n), t in gone.items():
            if (k, n) in new:
                if new[(k, n)] != t:
                    changed.append(f"{k} {n} ({f})")
            elif not exists_in_zone(k, n):
                removed.append(f"{k} {n} ({f})")
        added += [f"{k} {n} ({f})" for k, n in new if (k, n) not in gone and not base_has(k, n)]
    # a declaration removed from one file of the zone and added in another has moved
    key = lambda x: x.split(" (")[0]
    moved = {key(x) for x in removed} & {key(x) for x in added}
    return {"removed": [x for x in removed if key(x) not in moved], "changed": changed,
            "added": [x for x in added if key(x) not in moved]}

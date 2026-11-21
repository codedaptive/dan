# The API delta section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-4).

# ---------------------------------------------------------------- the API delta (h, done properly; Bob, 2026-11-07)
# A work order's public API change, from its diff and CodeGraph, never from raw text alone: declarations on removed
# lines that no longer exist in the zone are removed (one found elsewhere in the zone moved); a changed declaration
# line of a symbol that still exists is a changed signature; a declaration on an added line that the base lacks is
# added. Nothing here refuses: the delta sets the version bump (docs pass), drives the interface notice, and goes to
# Kong with the review request.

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


def _decl_pattern(kind, name):
    """POSIX ERE for `<kind> <name>` as whole words (git grep -E has no \\b or \\s)."""
    w = "[^A-Za-z0-9_]"
    return f"(^|{w}){kind}[[:space:]]+{re.escape(name)}({w}|$)"


def api_delta(team, rec):
    """{"removed": [...], "changed": [...], "added": [...]} of public declarations in the work order's own zone."""
    tree = rec["tree"]
    base = own_base(team, tree)
    removed, added, changed = [], [], []
    diff = out(tree, "diff", "-U0", base, "HEAD")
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
    zone_dirs = team.zones.get(rec["zone"], ["."])
    in_zone = lambda f: any(d in (".", "") or f.startswith(d + "/") for d in zone_dirs)
    test = lambda f: any(m in f for m in TEST_MARKS)

    def exists_in_zone(kind, name):
        """CodeGraph first (the tree's index, with the lead's edits); grep as the fallback when it cannot answer."""
        if team.c("codegraph", True) and shutil.which(CG):
            try:
                r = subprocess.run([CG, "query", name, "-p", tree, "-j", "-l", "50"], capture_output=True,
                                   text=True, timeout=60)
                hits = [h for h in _paths(json.loads(r.stdout)) if in_zone(h)]
                if r.returncode == 0:
                    return bool(hits)
            except (subprocess.TimeoutExpired, ValueError):
                pass
        r = git(tree, "grep", "-l", "-E", _decl_pattern(kind, name), "--", *zone_dirs, check=False)
        return bool(r.stdout.strip())

    for f in sorted(set(minus) | set(plus)):
        ext = os.path.splitext(f)[1]
        if ext not in DECL or not in_zone(f) or test(f):
            continue
        gone = {(k, n): t for k, n, t in _decls(minus.get(f, []), ext)}
        new = {(k, n): t for k, n, t in _decls(plus.get(f, []), ext)}
        for (k, n), t in gone.items():
            if (k, n) in new:
                if new[(k, n)] != t:
                    changed.append(f"{k} {n} ({f})")
            elif not exists_in_zone(k, n):
                removed.append(f"{k} {n} ({f})")
        for (k, n), t in new.items():
            if (k, n) in gone:
                continue
            base_has = git(tree, "grep", "-q", "-E", _decl_pattern(k, n), base, "--", *zone_dirs,
                           check=False).returncode == 0
            if not base_has:
                added.append(f"{k} {n} ({f})")
    # a declaration removed from one file of the zone and added in another has moved
    key = lambda x: x.split(" (")[0]
    moved = {key(x) for x in removed} & {key(x) for x in added}
    return {"removed": [x for x in removed if key(x) not in moved], "changed": changed,
            "added": [x for x in added if key(x) not in moved]}

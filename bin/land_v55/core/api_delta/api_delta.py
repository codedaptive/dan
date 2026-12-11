# api_delta: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- the API delta (h, done properly; Bob, 2026-11-07)
# A work order's public API change, from its diff and CodeGraph, never from raw text alone: declarations on removed
# lines that no longer exist in the zone are removed (one found elsewhere in the zone moved); a changed declaration
# line of a symbol that still exists is a changed signature; a declaration on an added line that the base lacks is
# added. Nothing here refuses: the delta sets the version bump (docs pass), drives the interface notice, and goes to
# Kong with the review request.

def _decl_pattern(kind, name):
    """POSIX ERE for `<kind> <name>` as whole words (git grep -E has no \\b or \\s)."""
    w = "[^A-Za-z0-9_]"
    return f"(^|{w}){kind}[[:space:]]+{re.escape(name)}({w}|$)"


def api_delta(team, rec):
    """{"removed": [...], "changed": [...], "added": [...]} of public declarations in the work order's own zone. With
    the codegraph setting on and the CLI not installed, one line says so and grep alone matches declarations."""
    tree = rec["tree"]
    base = own_base(team, tree)
    zone_dirs = team.zones.get(rec["zone"], ["."])
    in_zone = lambda f: any(d in (".", "") or f.startswith(d + "/") for d in zone_dirs)
    use_cg = team.c("codegraph", True)
    if use_cg and not shutil.which(CG):
        print("API delta: codegraph not installed, declarations matched by grep")
        use_cg = False

    def exists_in_zone(kind, name):
        """CodeGraph first (the tree's index, with the lead's edits); grep as the fallback when it cannot answer."""
        if use_cg:
            try:
                r = subprocess.run([CG, "query", name, "-p", tree, "-j", "-l", "50"], capture_output=True,
                                   text=True)
                hits = [h for h in _paths(json.loads(r.stdout)) if in_zone(h)]
                if r.returncode == 0:
                    return bool(hits)
            except ValueError:
                pass
        r = git(tree, "grep", "-l", "-E", _decl_pattern(kind, name), "--", *zone_dirs, check=False)
        return bool(r.stdout.strip())

    return api_classify(team, rec["zone"], out(tree, "diff", "-U0", base, "HEAD"), exists_in_zone,
                        lambda k, n: git(tree, "grep", "-q", "-E", _decl_pattern(k, n), base, "--", *zone_dirs,
                                         check=False).returncode == 0)

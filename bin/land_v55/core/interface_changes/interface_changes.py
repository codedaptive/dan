# interface_changes: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def interface_changes(team, rec):
    """{symbol: [zones outside rec's zone that call it]} for symbols whose declaration changed. The tool is ccting when
    the tree has ccting's index file (.codegraph/tessera.db, `CCTING_DB`) and ccting is installed, else CodeGraph.
    Best effort: without the tool it is empty and the gate alone decides. An incomplete callers answer keeps the
    zones it names and says so in rec["interface_error"]."""
    rec.pop("interface_error", None)
    tree = rec["tree"]
    tool = CCTING if (Path(tree) / ".codegraph" / CCTING_DB).exists() and shutil.which(CCTING) else CG
    if not team.c("interface", True) or not shutil.which(tool):
        rec["interface_error"] = "interface check off" if shutil.which(tool) else "no codegraph"
        return {}
    base = own_base(team, tree)
    blast, error = interface_blast(tool, tree, base)
    if error:
        rec["interface_error"] = error
        return {}
    plus = plus_lines(blast.get("changed", []))
    if base in MERGED_BASES:
        # A merged base: blast takes one merge base of it, so its lines may include landed work; keep the own lines.
        plus = own_plus(plus, diff_plus_lines(lambda *a, env=None: git(tree, *a, check=False, env=env), base))
    cache = {}

    def read(path):
        if path not in cache:
            try:
                cache[path] = (Path(tree) / path).read_text(errors="replace").splitlines()
            except OSError:
                cache[path] = []
        return cache[path]

    found = {}
    for seed in blast.get("seeds", []):
        if not declared_seed(seed, DECL_KINDS, TEST_MARKS) or not declaration_changed(seed, plus, read):
            continue
        zones, note = seed_zones(tool, tree, seed, lambda path: zone_of_file(team, path), rec["zone"])
        rec.update(note)
        if zones:
            found[f"{seed['name']} ({seed['path']}:{seed['span']})"] = zones
    return found

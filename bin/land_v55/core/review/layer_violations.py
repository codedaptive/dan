# layer_violations: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

SWIFT_PATH_DEP = re.compile(r'\.package\s*\(\s*(?:name:\s*"[^"]*"\s*,\s*)?path:\s*"([^"]+)"')
CARGO_PATH_DEP = re.compile(r'path\s*=\s*"([^"]+)"')


def layer_violations(team, ref, m=None):
    """[layers] order (lowest first, folders whose subfolders are packages), read from manifest m (default team.m, the
    manifest on disk): every path dependency from a package to a package in a higher layer, from Package.swift and
    Cargo.toml at ref."""
    order = [x.strip("/") for x in ((m if m is not None else team.m).get("layers") or {}).get("order", [])]
    files = out(team.repo, "ls-tree", "-r", "--name-only", ref).splitlines()
    mans = [f for f in files if f.endswith(("/Package.swift", "/Cargo.toml"))
            and not any(seg in f for seg in ("/.build/", "/checkouts/", "/target/", "/cargo-target/"))]

    def where(path):
        for i, L in enumerate(order):
            if path.startswith(L + "/"):
                rest = path[len(L) + 1:].split("/")
                return i, f"{L}/{rest[0]}"
        return None, None

    found = []
    for mf in mans:
        li, pkg = where(mf)
        if li is None:
            continue
        text = git(team.repo, "show", f"{ref}:{mf}", check=False).stdout
        pat = SWIFT_PATH_DEP if mf.endswith(".swift") else CARGO_PATH_DEP
        for n, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith(("//", "#")):
                continue
            for dep in pat.findall(line):
                target = os.path.normpath(os.path.join(os.path.dirname(mf), dep))
                lj, tpkg = where(target)
                if lj is not None and lj > li and tpkg != pkg:
                    found.append({"from": pkg, "from_layer": order[li], "to": tpkg, "to_layer": order[lj],
                                  "manifest": f"{mf}:{n}"})
    return order, found

"""Layers for landing reviews."""
import json
import os
import re
import sys

from dan.landing.shared.commands import die, git, out
from dan.ports.landing import LandingPorts

from .records import load_feature

SWIFT_PATH_DEP = re.compile(r'\.package\s*\(\s*(?:name:\s*"[^"]*"\s*,\s*)?path:\s*"([^"]+)"')
CARGO_PATH_DEP = re.compile(r'path\s*=\s*"([^"]+)"')


def layer_violations(team, ref, m=None, *, ports: LandingPorts):
    """[layers] order (lowest first, folders whose subfolders are packages), read from manifest m (default team.m, the
    manifest on disk): every path dependency from a package to a package in a higher layer, from Package.swift and
    Cargo.toml at ref."""
    order = [x.strip("/") for x in ((m if m is not None else team.m).get("layers") or {}).get("order", [])]
    files = out(ports, team.repo, "ls-tree", "-r", "--name-only", ref).splitlines()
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
        text = git(ports, team.repo, "show", f"{ref}:{mf}", check=False).stdout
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


def feature_layer_changes(team, feature: str, ref: str, found: list[dict], *, ports: LandingPorts) -> tuple[str, list[dict]]:
    fr = load_feature(team, feature, ports=ports)
    wos = fr["rounds"][-1]["wos"] if fr["rounds"] else [row["wo"] for row in fr["landed"]]
    hashes = [row["hash"] for row in fr["landed"] if row["wo"] in wos and row.get("hash")]
    if not hashes:
        die(ports, f"feature {feature} has no landed work order with a hash")
    first = min(hashes, key=lambda h: int(out(ports, team.repo, "rev-list", "--count", h)))
    _, before = layer_violations(team, f"{first}^", ports=ports)
    key = lambda violation: (violation["from"], violation["to"], violation["manifest"].rsplit(":", 1)[0])
    old = {key(violation) for violation in before}
    return f"{ref} (new since {first[:10]}^, feature {feature})", [violation for violation in found if key(violation) not in old]


def cmd_layers(team, a, *, ports: LandingPorts):
    """The layer violations at a ref (default landing; integration under [land] v55, where land-change lands on
    integration and there is no landing branch); with --feature, those its latest round added; with --change
    ([land] v55), those the published change added, with the dependency manifests read at its commit and its parent
    only (it wins over --ref and --feature), the text naming the change and --json's ref its commit. Under --change
    each side's order comes from the team manifest at its own commit, or from the disk copy for both sides when the
    manifest is outside the repo; a side whose manifest is in the repo but absent at its commit has no order and no
    violations, so a parent without it makes every violation at the commit new. No order prints a text line, even
    with --json."""
    from dan.landing.review.change_layers import change_layer_changes

    commit = None
    if a.change:
        order, commit, ref, found = change_layer_changes(ports, team, a.change)
        if not order:
            print(f"no [layers] order in {team.manifest} at {commit}: nothing to check")
            return
    else:
        ref = a.ref or (team.integration if team.v55 else team.landing)
        order, found = layer_violations(team, ref, ports=ports)
        if a.feature:
            ref, found = feature_layer_changes(team, a.feature, ref, found, ports=ports)
    if not order:
        print(f"no [layers] order in {team.manifest}: nothing to check")
        return
    if a.json:
        print(json.dumps({"ref": out(ports, team.repo, "rev-parse", commit or ref), "order": order, "violations": found}, indent=1))
    else:
        for v in found:
            print(f"LAYER {v['from']} ({v['from_layer']}) depends on {v['to']} ({v['to_layer']}): {v['manifest']}")
        print(f"layers: {len(found)} violation{'s' if len(found) != 1 else ''} at {ref} (order: {' < '.join(order)})")
    sys.exit(1 if found else 0)

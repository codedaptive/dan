from pathlib import Path

from dan.landing.reach.paths import zone_of_file
from dan.landing.review.history import own_base
from dan.landing.shared.commands import git
from dan.paths.testfile_rules import TEST_MARKS
from dan.ports.landing import LandingPorts
from dan.review.changes import own_plus
from dan.testsel.scope import declared_seed

CCTING_DB = "tessera.db"  # ccting's index file name under .codegraph/
DECL_KINDS = {
    "function",
    "method",
    "struct",
    "class",
    "protocol",
    "trait",
    "enum",
    "interface",
    "type_alias",
    "typealias",
    "constant",
    "constructor",
    "property",
    "field",
    "extension",
    "impl",
}


def plus_lines(changed):
    """{path: set of new-side line numbers added or changed} from codegraph blast's `changed`."""
    out_ = {}
    for c in changed:
        out_[c["path"]] = {
            l["n"] for h in c.get("hunks", []) for l in h.get("lines", []) if l.get("n") and l["sign"] == "+"
        }
    return out_


def declaration_changed(seed, plus, read):
    """True when a line of the seed's declaration changed: from its first line to the line that opens its body
    (`{`, a trailing `:` or `=`), at most 8 lines. Body-only edits are not interface changes (A1)."""
    try:
        start = int(seed["span"].split("-")[0].lstrip("L"))
    except (KeyError, ValueError):
        return False
    lines = read(seed["path"])
    decl = []
    for n in range(start, min(start + 8, len(lines) + 1)):
        decl.append(n)
        text = lines[n - 1].rstrip()
        if "{" in text or text.endswith(":") or text.endswith("=") or text.endswith(";"):
            break
    return bool(set(decl) & plus.get(seed["path"], set()))


def interface_changes(ports: LandingPorts, team, rec):
    """{symbol: [zones outside rec's zone that call it]} for symbols whose declaration changed. The tool is ccting when
    the tree has ccting's index file (.codegraph/tessera.db, `CCTING_DB`) and ccting is installed, else CodeGraph.
    Best effort: without the tool it is empty and the gate alone decides. An incomplete callers answer keeps the
    zones it names and says so in rec["interface_error"]."""
    rec.pop("interface_error", None)
    tree = rec["tree"]
    tool = (
        ports.ting
        if ports.files.exists(Path(tree) / ".codegraph" / CCTING_DB) and ports.which(ports.ting)
        else ports.graph
    )
    if not team.c("interface", True) or not ports.which(tool):
        rec["interface_error"] = "interface check off" if ports.which(tool) else "no codegraph"
        return {}
    base = own_base(team, tree, ports=ports)
    blast, error = ports.interface_blast(tool, tree, base)
    if error:
        rec["interface_error"] = error
        return {}
    plus = plus_lines(blast.get("changed", []))
    if base in ports.merged_bases:
        # A merged base: blast takes one merge base of it, so its lines may include landed work; keep the own lines.
        plus = own_plus(
            plus, ports.diff_plus_lines(lambda *a, env=None: git(ports, tree, *a, check=False, env=env), base)
        )
    cache = {}

    def read(path):
        if path not in cache:
            try:
                cache[path] = ports.files.read_text(Path(tree) / path, errors="replace").splitlines()
            except OSError:
                cache[path] = []
        return cache[path]

    found = {}
    for seed in blast.get("seeds", []):
        if not declared_seed(seed, DECL_KINDS, TEST_MARKS) or not declaration_changed(seed, plus, read):
            continue
        zones, note = ports.seed_zones(tool, tree, seed, lambda path: zone_of_file(team, path), rec["zone"])
        rec.update(note)
        if zones:
            found[f"{seed['name']} ({seed['path']}:{seed['span']})"] = zones
    return found

import json
import os
import re
from collections.abc import Callable

from dan.landing.review.history import own_base
from dan.landing.shared.commands import command_text, git, out
from dan.paths.testfile_rules import TEST_MARKS
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.scope import json_paths as _paths

DECL = {
    ".swift": re.compile(
        r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:public|open)\s+(?:(?:final|static|class|override|mutating|nonmutating|convenience|required|indirect|nonisolated|dynamic|lazy|weak|unowned)\s+)*"
        r"(func|var|let|class|struct|enum|protocol|typealias|actor|init|subscript|case)\b\s*([A-Za-z_][A-Za-z0-9_]*)?"
    ),
    ".rs": re.compile(
        r"^\s*pub\s+(?:(?:async|const|unsafe|extern\s+\"[^\"]*\")\s+)*(fn|struct|enum|trait|type|const|static|mod|union)\s+([A-Za-z_][A-Za-z0-9_]*)"
    ),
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


def api_classify(
    team: Team, zone: str, diff: str, exists_in_zone: Callable[[str, str], bool], base_has: Callable[[str, str], bool]
) -> dict:
    """{"removed": [...], "changed": [...], "added": [...]} of the public declarations a `git diff -U0` changes in the
    zone's own non-test files. exists_in_zone(kind, name) says whether the zone still declares it after the change,
    base_has(kind, name) whether it did before; api_delta answers them from a work order's tree, api_range_delta
    from two commits."""
    minus, plus = _diff_lines(diff)
    zone_dirs = team.zones.get(zone, ["."])
    removed, added, changed = [], [], []
    for f in sorted(set(minus) | set(plus)):
        ext = os.path.splitext(f)[1]
        if (
            ext not in DECL
            or not any(d in (".", "") or f.startswith(d + "/") for d in zone_dirs)
            or any(m in f for m in TEST_MARKS)
        ):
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
    return {
        "removed": [x for x in removed if key(x) not in moved],
        "changed": changed,
        "added": [x for x in added if key(x) not in moved],
    }


# A work order's public API change, from its diff and CodeGraph, never from raw text alone: declarations on removed
# lines that no longer exist in the zone are removed (one found elsewhere in the zone moved); a changed declaration
# line of a symbol that still exists is a changed signature; a declaration on an added line that the base lacks is
# added. Nothing here refuses: the delta sets the version bump (docs pass), drives the interface notice, and goes to
# Kong with the review request.


def _decl_pattern(kind, name):
    """POSIX ERE for `<kind> <name>` as whole words (git grep -E has no \\b or \\s)."""
    w = "[^A-Za-z0-9_]"
    return f"(^|{w}){kind}[[:space:]]+{re.escape(name)}({w}|$)"


def api_delta(ports: LandingPorts, team, rec):
    """{"removed": [...], "changed": [...], "added": [...]} of public declarations in the work order's own zone. With
    the codegraph setting on and the CLI not installed, one line says so and grep alone matches declarations."""
    tree = rec["tree"]
    base = own_base(team, tree, ports=ports)
    zone_dirs = team.zones.get(rec["zone"], ["."])
    in_zone = lambda f: any(d in (".", "") or f.startswith(d + "/") for d in zone_dirs)
    use_cg = team.c("codegraph", True)
    if use_cg and not ports.which(ports.graph):
        ports.emit("API delta: codegraph not installed, declarations matched by grep")
        use_cg = False

    def exists_in_zone(kind, name):
        """CodeGraph first (the tree's index, with the lead's edits); grep as the fallback when it cannot answer."""
        if use_cg:
            try:
                r = command_text(ports, [ports.graph, "query", name, "-p", tree, "-j", "-l", "50"])
                hits = [h for h in _paths(json.loads(r.stdout)) if in_zone(h)]
                if r.returncode == 0:
                    return bool(hits)
            except ValueError:
                pass
        r = git(ports, tree, "grep", "-l", "-E", _decl_pattern(kind, name), "--", *zone_dirs, check=False)
        return bool(r.stdout.strip())

    return api_classify(
        team,
        rec["zone"],
        out(ports, tree, "diff", "-U0", base, "HEAD"),
        exists_in_zone,
        lambda k, n: (
            git(ports, tree, "grep", "-q", "-E", _decl_pattern(k, n), base, "--", *zone_dirs, check=False).returncode
            == 0
        ),
    )


def api_range_delta(ports: LandingPorts, team: Team, zone: str, prev: str, landed: str) -> dict:
    """api_delta's {"removed", "changed", "added"} for the zone over the commits prev..landed in team.repo, for a
    landing with no work-order tree (a v5.5 squash at G8). With no tree there is no index to ask, so a declaration
    exists when `git grep` finds it in the zone's folders at landed, and the base has it when it is found at prev."""
    zone_dirs = team.zones.get(zone, ["."])

    def declared(revision, kind, name):
        return (
            git(
                ports, team.repo, "grep", "-q", "-E", _decl_pattern(kind, name), revision, "--", *zone_dirs, check=False
            ).returncode
            == 0
        )

    return api_classify(
        team,
        zone,
        out(ports, team.repo, "diff", "-U0", prev, landed),
        lambda k, n: declared(landed, k, n),
        lambda k, n: declared(prev, k, n),
    )

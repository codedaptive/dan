from dan.landing.docs_pass.versions import DOC_LEVEL
from dan.landing.queue.walls import g1_outside_walls
from dan.landing.reach.paths import changed_files
from dan.landing.review.history import own_commits, review_files
from dan.landing.shared.commands import die, git, out
from dan.paths.patterns import path_matches
from dan.ports.landing import LandingPorts


def declares_doc_level(team, rec: dict, *, ports: LandingPorts) -> bool:
    """Its own commits (or a land --doc-level --doc already recorded) state a level for a named document that exists on integration (a
    fix-forward for a missing Doc-Level line: moot #3882). Such a work order changes no file and lands as docs only;
    docs_pass records the level for the next stamp."""
    text = out(ports, rec["tree"], "log", "--no-merges", "--format=%B", f"{team.integration}..HEAD")
    named = [m.group(1) for m in DOC_LEVEL.finditer(text) if m.group(1)]
    named += [x["doc"] for x in rec.get("doc_level", []) if x.get("doc")]
    return any(git(ports, team.repo, "cat-file", "-e", f"{team.integration}:{path}", check=False).returncode == 0
               for path in named)


def work_order_files(team, rec: dict, partners=(), *, ports: LandingPorts) -> list[str]:
    """The files rec's own commits change that its tree still differs on from integration. Its commits are
    own_commits at its HEAD, with partners (the other --with members' records) giving their trees' HEADs: a member
    that merged a partner's tip, as ordered, is then not refused for the partner's files, and every commit it drops
    is in that partner's own files, so the partner's walls check sees it. A hand-made edit rec makes in the merge commit
    itself stays rec's, and so does a commit merged from anywhere else (a lane outside the set, or a side branch of
    rec's own) unless a partner's first-parent chain carries it too. A fast-forward onto a partner's tip keeps the
    partner's commits rec's: the member is refused as a lone work order would be, and a --no-ff merge is the remedy."""
    head = out(ports, rec["tree"], "rev-parse", "HEAD")
    own = set(review_files(team, own_commits(team, head, [out(ports, partner["tree"], "rev-parse", "HEAD")
                                                         for partner in partners], [], ports=ports), ports=ports))
    return [file for file in changed_files(ports, rec["tree"], team.integration) if file in own]


def check_work_order(team, rec: dict, partners=(), *, ports: LandingPorts) -> list[str]:
    """Refuse edits outside the zone's walls before spending a build slot or merging integration (SPEC v5.5 §17: each
    zone keeps its own walls). The walls are read as the zone guard reads them (§18 step 3, "Three readings of the
    walls"; outside_walls): orchestrator_owns first, the zone's reference docs only in the guard's reference folders,
    a lock file anywhere unless orchestrator_owns names it (only when the guard's walls can be read), and for orc no
    file inside a code package folder but a docs-stamp cut's own recorded documents (stamp_cut_paths), each such file
    listed with the lane whose area covers it, or "no lane". A generated file outside the zone lands with the change
    that edits its input, unless the manifest's orchestrator_owns names it, and, on a team that tests through ccjin
    (runs_ccjin), a ccjin receipt (or the tests list it names) under validation/jin/ lands when ccjin accepts it for a
    declared check, or when the request removes a receipt or a tests list while the request's commit holds an accepted
    receipt for that check; on any other team
    no receipt lands (§18; g1_outside_walls). partners are the other set members'
    records: a commit on a partner's own first-parent chain and not on rec's is the partner's, walled in the
    partner's check; every other commit, a fast-forward onto a partner's tip included, is rec's, and so is a
    hand-made edit in a merge commit itself (work_order_files, own_commits)."""
    if out(ports, rec["tree"], "status", "--porcelain", "--untracked-files=no"):
        die(ports, f"{rec['wo']}: the tree has uncommitted changes; commit them first")
    files = work_order_files(team, rec, partners, ports=ports)
    if not files and not declares_doc_level(team, rec, ports=ports):
        die(ports, f"{rec['wo']}: nothing to land: no change against {team.integration}. A work order that only states a "
            "document's level lands with `Doc-Level: <repo path> <level>` in its own commit.")
    outside = g1_outside_walls(team, rec, files, ports=ports)
    if outside:
        if rec["zone"] == "orc":
            outside = [f"{f} ({_package_lane(team, f)})" for f in outside]
        die(ports, f"{rec['wo']}: changes files outside zone {rec['zone']} (walls):\n  " + "\n  ".join(outside) +
            "\nThose go to their zone as a work order of its own.")
    return files


def _package_lane(team, f: str) -> str:
    """"lane <name>" for the first lane of team.zones whose dirs cover f (orc itself and whole-repo dirs skipped), or
    "no lane"."""
    lane = next((z for z, dirs in team.zones.items() if z != "orc"
                 for d in dirs if d not in (".", "") and path_matches(f, d)), None)
    return f"lane {lane}" if lane else "no lane"

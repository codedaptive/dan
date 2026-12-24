"""Requests for landing reviews."""
import json
import shlex

from dan.landing.shared.commands import now, out
from dan.landing.shared.tool_made import tool_made
from dan.landing.shared.tool_trailer import tool_trailer
from dan.paths.new_stored_names import NEW_STORED
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import Stamp, stamp

from .history import landed_refs, own_commits, partner_tips
from .records import feature_of, review_path
from .rereview import reviewer_ranges, stage3_reviewers


def tool_made_reason(rec: dict, messages: list[str], *, ports: LandingPorts) -> str | None:
    if tool_made(rec.get("made_by")) and all(tool_trailer(message) for message in messages):
        return "made by " + NEW_STORED.made_by
    return None


def stage3_record(team, rec: dict, members: list[dict] | None = None, *, ports: LandingPorts) -> dict:
    p = review_path(team, rec['wo'])
    previous = json.loads(ports.files.read_text(p)) if ports.files.exists(p) else {}
    seen = previous.get("seen", {})
    commits = own_commits(team, rec["tip"], partner_tips(rec, members), [], ports=ports)
    made = tool_made_reason(rec, [out(ports, team.repo, "show", "-s", "--format=%B", commit) for commit in commits], ports=ports)
    want = [] if made else stage3_reviewers(team)
    want = list(dict.fromkeys([*want, *(name for name, result in previous.get("reviewers", {}).items() if result == "findings")]))
    ranges = reviewer_ranges(team, rec, previous, want, members, ports=ports)
    for reviewer in ranges:
        seen.setdefault(reviewer, [])
    return {"stage": 3, "wo": rec["wo"], "zone": rec["zone"], "feature": feature_of(rec), "tip": rec["tip"],
            "tree": rec.get("tree"), "reviewers": {name: "pending" for name in ranges}, "commits": ranges, "seen": seen,
            "requested": now(ports), "state": "pending" if ranges else "land"}


def queue_stage3(team, recs: list[dict], entry: dict, queued: str, *, ports: LandingPorts) -> dict[str, list[dict]]:
    rows = [stage3_record(team, rec, members=recs, ports=ports) for rec in recs]
    if len(recs) > 1:
        # A --with set lands in one step (Stage 4), so a member is judged beside the others' commits: a docs member
        # describing a code member is true at the set's tip, not at landing (Orc-Tessera #3927, 2026-11-12).
        for rec, row in zip(recs, rows):
            row["with"] = [{"wo": o["wo"], "zone": o["zone"], "tip": o["tip"]} for o in recs if o is not rec]
    requests = {}
    for rec, row in zip(recs, rows):
        rec["queued"] = queued
        team.save_wo(rec)
        ports.files.write_text(review_path(team, rec['wo']), json.dumps(row, indent=1) + "\n")
        for reviewer in row["reviewers"]:
            requests.setdefault(reviewer, []).append(dict(row, recipient=reviewer))
    entry["review"] = "pending" if requests else "land"
    ports.files.write_text(team.dir / "queue" / f"{stamp(ports.clock.now(), Stamp.TICKET)}-{entry['wo']}.json", json.dumps(entry, indent=1) + "\n")
    return requests


def stage3_request(team, items: list[dict], *, ports: LandingPorts) -> str:
    lines = []
    # A lone work order's command and the set's whole-commits line exclude what review_range does (codeteam-jj
    # #3840); a set member's command shows its own range from stage3_record, without its partners' merged commits.
    landed = landed_refs(team, team.repo, ports=ports)
    trees = "; ".join(f"{row['wo']}: {row['tree']}" for row in items if row.get("tree"))
    for row in items:
        seen = row["seen"].get(row["recipient"], [])
        command = shlex.join(["git", "-C", str(team.repo), "show", "--cc", *row["commits"].get(row["recipient"], [])]
                             if row.get("with") else
                             ["git", "-C", str(team.repo), "log", "--no-merges", "-p", row["tip"], "--not",
                              *landed, *seen])
        line = (f"{row['wo']} (zone {row['zone']}, feature {row['feature']}): {command}; "
                f"codeteam-land {team.manifest} reviewed {row['wo']}")
        if row.get("with"):
            others = ", ".join(f"{o['wo']} (zone {o['zone']}, tip {o['tip'][:10]})" for o in row["with"])
            whole = shlex.join(["git", "-C", str(team.repo), "log", "--no-merges", "-p", row["tip"],
                                *(o["tip"] for o in row["with"]), "--not", *landed])
            line += (f". It lands in one step with {others} (land --with): judge what it says about their code at "
                     f"their tips, not at landing. The set's commits together: {whole}. A finding may name any member "
                     f"of the set, with that member's --wo and --zone; `reviewed {row['wo']}` then sends the whole set "
                     "back. A member with no review line of its own here holds its verdict already and takes no "
                     "`reviewed`")
        lines.append(line)
    # Spec v5.4 Stage 3 reviews a work order's own commits. A two-dot diff of its tip against landing also shows, as
    # reverted, whatever landed after the tree's last merge, which the landing merge keeps (Orc-Tessera #3932,
    # 2026-11-12: docs-extract-vcs bounced for reverting sync.md, a file it never touched).
    return ("Stage 3 review before landing: " + "; ".join(lines) +
            f". Judge each work order by these commits, its own changes. For a net view use three dots, "
            f"`git diff {team.landing}...<tip>` (from its merge base), never a two-dot diff of the tip against "
            f"{team.landing}: work landed after the tree's last merge shows there as reverted, and landing keeps it."
            f" Findings: codeteam-land {team.manifest} finding <feature> --wo <wo> --zone <zone> "
            "--where <file:line> --severity 1|2|3 --kind <kind> --what <text>. "
            "Then run `reviewed` for each work order in every case: with findings filed it sends them to the zone's "
            "coordinator, with none the work order lands. The lead fixes findings in the same tree and runs land again. "
            "A security finding (--kind security) holds nothing (rule 12): it goes to the orchestrator at once as a "
            "fix-forward for the owning zone, and the work order lands if nothing else is found. "
            "A comment or doc finding is not filed: fix it yourself in the work order's tree"
            f"{f' ({trees})' if trees else ''}, run `codeteam-land {team.manifest} doc-fix <wo> -m <message>`, "
            "read the commit it prints, then run `reviewed`; what doc-fix refuses as code (a code-read document under "
            "roles/ included) is filed as a finding, and a filed finding of any kind but security still sends the work "
            "order back. A spec or rule document's words govern work, so doc-fix refuses it too, but not as code, "
            "and it holds nothing (Orc #6607): a refused document under docs/design/ or rules/ is not filed now: "
            "revert it in the tree and run doc-fix again for the rest; it is a fix-forward for the file's owner, filed "
            "with `finding` once the work order has landed (SPEC v5.4:61). A test in the wrong group is "
            "moved with doc-fix the same way when it moves into integration or validation (its file moved or renamed "
            "unchanged, or only its TEST_GROUP gate lines changed); a move into unit is filed as a finding.")

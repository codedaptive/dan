# The review section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-4).
# Over 150 lines until land-4 splits it into one file per symbol: land-2 moved the section whole.

# ---------------------------------------------------------------- review
# Stage 3 (the guard alone) reviews work-order commits before landing; Nagatha writes tests in feature rounds after
# landing. Perkins is not a feature owner: he reviews landed work when his orchestrator asks (D561).

FINDING_KINDS = ("spec", "architecture", "boundary", "layer", "security", "test", "comment", "convention", "other")


def ra(team):
    """Feature review settings and the window for the first-time landing report."""
    c = team.cfg.get("review_after") or {}
    return {"enabled": bool(c.get("enabled", True)), "first_time_days": float(c.get("first_time_days", 7)),
            "feature_wait_hours": float(c.get("feature_wait_hours", 4)), "owners": c.get("owners")}


def owners(team):
    """Feature test writers present on the team; the guard reviews before landing. Perkins is not an owner: he reviews
    landed work when his orchestrator asks (D561)."""
    names = {x.get("name") for x in team.m.get("assistants", [])}
    want = ra(team)["owners"] or ["Nagatha"]
    guard = team.c("kong", team.m.get("guard", "Kong"))
    return [o for o in want if o not in (guard, "Perkins") and o in names]


def safe(name):
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def feature_of(rec):
    """A work order's feature; one with no tag is a feature of one (Bob's condition 2)."""
    return rec.get("feature") or rec["wo"]


def tag_wo(team, rec, feature, fixes, replace=False):
    """Tag a work order with its feature and the findings and slow-tests follow-ups it fixes. Every id in fixes must
    be an open finding or an open slow-tests follow-up, and is checked before tag_wo changes rec or the feature file
    (a land's caller has already updated the record by then). A land (replace=True) with fixes makes them the whole
    list, removing a list left empty, and keeps both lists when fixes is absent or empty; wo-tag (replace=False) adds
    to them."""
    check_fix_ids(team, fixes)
    if feature:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", feature):
            die(f"feature name {feature!r}: letters, digits, '.', '_' and '-' only")
        rec["feature"] = feature
        with Lock(team):
            fr = load_feature(team, feature)
            fr["tagged"] = True
            save_feature(team, fr)
    if not fixes:
        return
    slow = {fid for fid in fixes if re.fullmatch(r"slow#\d+", fid)}
    for key, ids in (("fixes", set(fixes) - slow), ("slow_fixes", slow)):
        kept = ids if replace else ids | set(rec.get(key, []))
        if kept:
            rec[key] = sorted(kept)
        else:
            rec.pop(key, None)


# features: land/features/<feature>.json

def feature_path(team, f):
    return team.dir / "features" / f"{safe(f)}.json"


def load_feature(team, f):
    try:
        return json.loads(feature_path(team, f).read_text())
    except (OSError, ValueError):
        return {"feature": f, "tagged": False, "done": False, "landed": [], "rounds": []}


def save_feature(team, fr):
    p = feature_path(team, fr["feature"])
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(fr, indent=1) + "\n")


def open_tagged(team, f):
    return [p.stem for p, rec in open_records(team) if rec.get("feature") == f]


def unreviewed(fr):
    done = {w for r in fr["rounds"] for w in r["wos"]}
    return [x for x in fr["landed"] if x["wo"] not in done]


def review_records(team: Team) -> dict[str, dict]:
    return {r["wo"]: r for p in sorted((team.dir / "reviews").glob("*.json"))
            for r in [json.loads(p.read_text())] if r.get("stage") == 3}


def read_landing_rows(team: Team) -> list[dict]:
    p = team.dir / "landed.log"
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []


def set_inner_commits(team: Team) -> set[str]:
    """The landing commits of a --with set's members before its last. Stage 4 merges a set member by member and moves
    landing once, to the last, so only that commit holds the whole set; Stages 6 and 7 never stop at the others
    (Orc-Moot #4017, D368: Stage 7 promoted GeniusLocusKit's changed API without mootx01's caller change). A row
    names its set since D368; an older one is read from its work order's landed record."""
    groups: dict[tuple[str, ...], list[str]] = {}
    for row in read_landing_rows(team):
        if not row.get("hash") or not row.get("wos"):
            continue
        members = row.get("set")
        if not members:
            try:
                members = (landed_rec(team, row["wos"][0]) or {}).get("set")
            except (OSError, ValueError):
                members = None
        if members and len(members) > 1:
            groups.setdefault(tuple(sorted(members)), []).append(row["hash"])
    return {commit for commits in groups.values() for commit in commits[:-1]}


LANDED_ARCHIVES = "refs/archive/landing*"      # a copy of landing kept before a history rewrite is landed work too


def landed_refs(team: Team, cwd) -> list[str]:
    """landing, integration and every archived copy of landing: whatever is reachable from them is not a work
    order's own (moot, 2026-11-11: landing's messages were rewritten, so trees cut before the rewrite hold the old
    hashes, which only the archive keeps)."""
    archived = []
    try:
        found = git(cwd, "for-each-ref", "--format=%(refname)", LANDED_ARCHIVES, check=False)
        if found.returncode == 0:
            archived = (getattr(found, "stdout", "") or "").split()
    except OSError:                     # no such folder: nothing archived to exclude
        pass
    return [f"refs/heads/{team.landing}", f"refs/heads/{team.integration}", *archived]


def own_base(team: Team, tree, tip: str = "HEAD") -> str:
    """The newest commit the tree shares with landed work: everything after it is the work order's own. A tree cut
    before a team's move holds the old integration (now landing or its archive), and a fix tree may have merged
    landing (Orc #3812): both are measured from what they hold, never from today's integration. When the tree meets
    landed work at incomparable bases (a criss-cross: it merged work that landing then merged with integration), it
    returns a commit merging those bases, which the tree does not hold, and records it in MERGED_BASES so
    changed_files diffs it two-dot (D473). Bases that conflict cannot be merged; then it returns the loop's
    answer: a base is kept only when the one held is its ancestor, so of incomparable bases the first found."""
    best = None
    try:
        refs = landed_refs(team, tree)
        for ref in refs:
            found = git(tree, "merge-base", tip, ref, check=False)
            commit = (getattr(found, "stdout", "") or "").strip()
            if found.returncode or not commit:
                continue
            if best is None or git(tree, "merge-base", "--is-ancestor", best, commit, check=False).returncode == 0:
                best = commit
        merged = merged_base(lambda *a, env=None: git(tree, *a, check=False, env=env), tip, refs)
        if merged:
            MERGED_BASES.add(merged)
    except OSError:                     # no tree to read: measure from integration
        return team.integration
    return merged or best or team.integration


def review_range(team: Team, tip: str, seen: list[str]) -> list[str]:
    return out(team.repo, "rev-list", "--no-merges", tip, "--not", *landed_refs(team, team.repo), *seen).splitlines()


def tool_made_reason(rec: dict, messages: list[str]) -> str | None:
    if rec.get("made_by") == "codeteam-land" and all(MADE_BY in message.splitlines() for message in messages):
        return "made by codeteam-land"
    return None


def stage3_reviewers(team: Team) -> list[str]:
    """The guard alone. Perkins reviews landed work when his orchestrator asks, not in Stage 3 or the feature rounds
    (rule 12, D561)."""
    return [team.c("kong", team.m.get("guard", "Kong"))]


def review_files(team: Team, commits: list[str]) -> list[str]:
    return list(dict.fromkeys(file for commit in commits for file in
                             out(team.repo, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", commit).splitlines()))


def stage3_record(team: Team, rec: dict, members: list[dict] | None = None) -> dict:
    p = team.dir / "reviews" / f"{safe(rec['wo'])}.json"
    previous = json.loads(p.read_text()) if p.exists() else {}
    seen = previous.get("seen", {})
    commits = review_range(team, rec["tip"], [])
    made = tool_made_reason(rec, [out(team.repo, "show", "-s", "--format=%B", commit) for commit in commits])
    want = [] if made else stage3_reviewers(team)
    want = list(dict.fromkeys([*want, *(name for name, result in previous.get("reviewers", {}).items() if result == "findings")]))
    ranges = reviewer_ranges(team, rec, previous, want, members)
    for reviewer in ranges:
        seen.setdefault(reviewer, [])
    return {"stage": 3, "wo": rec["wo"], "zone": rec["zone"], "feature": feature_of(rec), "tip": rec["tip"],
            "tree": rec.get("tree"), "reviewers": {name: "pending" for name in ranges}, "commits": ranges, "seen": seen,
            "requested": now(), "state": "pending" if ranges else "land"}


def commit_times(team: Team, commits: list[str]) -> dict[str, int]:
    """Each commit's committer time, in seconds."""
    if not commits:
        return {}
    lines = out(team.repo, "show", "-s", "--format=%H %ct", *commits).split()
    return {lines[i]: int(lines[i + 1]) for i in range(0, len(lines) - 1, 2)}


def fix_answered(team: Team, finding: dict, rec: dict, members: list[dict]) -> bool:
    """A work order of the landing set that names the finding with --fixes has its own commit made after the finding.
    A --with partner's commit counts only where the finding's reviewers are Stage 3 reviewers, who see the partner's
    commits with the set (D365, Orc-Aimodel #4009: a test fix carried in data's work order, tests/ being data's wall)."""
    try:
        when = dt.datetime.fromisoformat(finding["time"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return False
    for member in members:
        if finding["id"] not in (member.get("fixes") or []):
            continue
        commits = review_range(team, member["tip"], [])
        later = [c for c, t in commit_times(team, commits).items() if t > when]
        if not later:
            continue
        if member["wo"] == rec["wo"]:
            return True
        reviewers = set(stage3_reviewers(team))
        if {finding.get("by"), *finding.get("also", [])} <= reviewers:
            return True
    return False


def open_holding_findings(team: Team, wo: str) -> list[dict]:
    """The open findings on wo that hold it. Findings dropped with finding-drop (judged not real) hold nothing: with no
    finding on the work order still open, it lands as it is (Orc-Tessera #3816, Orc-Aimodel #3813). Nor does a
    security finding (rule 12, D552)."""
    return [f for f in all_findings(team) if wo in f.get("wos", []) and f["state"] == "open" and finding_holds(f)]


def commits_after_findings(team: Team, rec: dict, previous: dict, reviewer: str,
                           members: list[dict] | None) -> list[str]:
    """The commits a reviewer whose findings sent rec back sees again when it has seen every commit since: [] when
    nothing holds rec any more; dies (GATE) while a finding that holds is open with no fix committed after it."""
    found = open_holding_findings(team, rec["wo"])
    if not found:
        return []
    if previous.get("tip") and previous["tip"] != rec["tip"]:
        # Only a merge since the findings (wo-pull brought promoted work that fixes them): the reviewer sees the work
        # order's own commits again at the new tip (Orc-Moot #3871).
        new = review_range(team, rec["tip"], [])
        if new:
            return new
    # A finding the set claims with --fixes and answered with a later commit holds nothing: the reviewer has seen this
    # work order's commits, and reviews a partner's with the set (D365, Orc-Aimodel #4009).
    ids = [f["id"] for f in found if not fix_answered(team, f, rec, members or [rec])]
    if ids:
        die(f"{rec['wo']}: nothing committed since findings by {reviewer}: {', '.join(ids)}. A fix committed "
            "after a finding, in this work order or a --with partner, counts when land names it with --fixes", GATE)
    return []


def reviewer_ranges(team: Team, rec: dict, previous: dict, want: list[str],
                    members: list[dict] | None = None) -> dict[str, list[str]]:
    """Each reviewer's unseen commits of the work order. `members` is its landing set (itself alone by default)."""
    ranges = {}
    for reviewer in want:
        new = review_range(team, rec["tip"], previous.get("seen", {}).get(reviewer, []))
        had_findings = previous.get("reviewers", {}).get(reviewer) == "findings"
        if had_findings and not new:
            new = commits_after_findings(team, rec, previous, reviewer, members)
        if not new:
            continue
        ranges[reviewer] = new
    return ranges


def queue_stage3(team: Team, recs: list[dict], entry: dict, queued: str) -> dict[str, list[dict]]:
    rows = [stage3_record(team, rec, members=recs) for rec in recs]
    if len(recs) > 1:
        # A --with set lands in one step (Stage 4), so a member is judged beside the others' commits: a docs member
        # describing a code member is true at the set's tip, not at landing (Orc-Tessera #3927, 2026-11-12).
        for rec, row in zip(recs, rows):
            row["with"] = [{"wo": o["wo"], "zone": o["zone"], "tip": o["tip"]} for o in recs if o is not rec]
    requests = {}
    for rec, row in zip(recs, rows):
        rec["queued"] = queued
        team.save_wo(rec)
        (team.dir / "reviews" / f"{safe(rec['wo'])}.json").write_text(json.dumps(row, indent=1) + "\n")
        for reviewer in row["reviewers"]:
            requests.setdefault(reviewer, []).append(dict(row, recipient=reviewer))
    entry["review"] = "pending" if requests else "land"
    (team.dir / "queue" / f"{time.strftime('%Y%m%d-%H%M%S')}-{entry['wo']}.json").write_text(json.dumps(entry, indent=1) + "\n")
    return requests


def stage3_request(team: Team, items: list[dict]) -> str:
    lines = []
    landed = landed_refs(team, team.repo)       # the same exclusions as review_range (codeteam-jj #3840)
    trees = "; ".join(f"{row['wo']}: {row['tree']}" for row in items if row.get("tree"))
    for row in items:
        seen = row["seen"].get(row["recipient"], [])
        command = shlex.join(["git", "-C", str(team.repo), "log", "--no-merges", "-p", row["tip"], "--not",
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


def verdict_findings(team: Team, wo: str, reviewer: str, since: str) -> list[dict]:
    """The findings the reviewer filed on wo since the review was requested that send it back: not dropped, and not
    a security finding, which holds nothing (rule 12, D552)."""
    return [f for f in all_findings(team) if reviewer_finding(f, wo, [reviewer]) and finding_holds(f)
            and f["state"] != "dropped" and f["time"] >= since]


def stage3_verdict(team: Team, path: Path, row: dict, reviewer: str) -> None:
    findings = verdict_findings(team, row["wo"], reviewer, row["requested"])
    # Findings this reviewer filed on another member of the set during this review (finding_work_orders, D390).
    partners = {o["wo"]: found for o in row.get("with", [])
                if (found := verdict_findings(team, o["wo"], reviewer, row["requested"]))}
    row["seen"].setdefault(reviewer, []).append(row["tip"])
    row["reviewers"][reviewer] = "findings" if findings else "pass"
    if findings:
        row["state"] = "findings"
        save_record(path, row)
        send_review_back(team, row, findings, reviewer)
    elif all(value == "pass" for value in row["reviewers"].values()):
        accept_stage3(team, row)
    save_record(path, row)
    finish_set_verdict(team, row, partners, reviewer)
    print(f"{row['wo']}: {row['reviewers'][reviewer]} by {reviewer}; {review_entry_notice(team, row['wo'])}"
          + (f"; the set went back with findings on {', '.join(partners)}" if partners else ""))


def finish_set_verdict(team: Team, row: dict, partners: dict[str, list[dict]], reviewer: str) -> None:
    """After the verdict on row: each set member with findings filed in this review goes back with them, and a work
    order cleared to land with no member sent back releases its queue entry."""
    for wo, found in partners.items():
        partner_review_back(team, wo, found, reviewer, row["wo"])
    if row["state"] == "land" and not partners:
        release_reviewed_entry(team, row["wo"])


def partner_review_back(team: Team, wo: str, findings: list[dict], reviewer: str, via: str) -> None:
    """A set member's findings, filed while the reviewer judged `via`: the member's own record says findings, so its
    next land needs a fix (reviewer_ranges), and the set leaves the queue as for findings on `via` itself."""
    path = team.dir / "reviews" / f"{safe(wo)}.json"
    other = json.loads(path.read_text())
    other["reviewers"][reviewer] = "findings"
    other["state"] = "findings"
    seen = other.setdefault("seen", {}).setdefault(reviewer, [])
    if other["tip"] not in seen:
        seen.append(other["tip"])
    save_record(path, other)
    send_review_back(team, other, findings, reviewer, via=via)


def reviewer_finding(finding: dict, wo: str, reviewers: Iterable[str]) -> bool:
    return wo in finding.get("wos", []) and any(
        finding.get("by") == reviewer or reviewer in finding.get("also", []) for reviewer in reviewers)


def accept_stage3(team: Team, row: dict) -> None:
    row["state"] = "land"
    for finding in list(all_findings(team)):
        if finding["state"] == "open" and "test" not in finding and finding_holds(finding) \
                and reviewer_finding(finding, row["wo"], row["seen"]):
            update_finding(team, finding["id"], state="closed", reason="fixed before landing", closed=now())


def release_reviewed_entry(team: Team, wo: str) -> None:
    p = entry_path(team, wo)
    if p is None:
        return
    entry = json.loads(p.read_text())
    records = review_records(team)
    if all(records.get(member, {}).get("state") == "land" for member in entry["wos"]):
        entry["review"] = "land"
        p.write_text(json.dumps(entry, indent=1) + "\n")


def send_review_back(team: Team, row: dict, findings: list[dict], reviewer: str, via: str | None = None) -> None:
    p = entry_path(team, row["wo"])
    wos = json.loads(p.read_text())["wos"] if p else [row["wo"]]
    if p:
        p.unlink()
    for wo in wos:
        rec = team.wo(wo)
        rec.pop("queued", None)
        team.save_wo(rec)
    to = team.c("orchestrator", "orc") if row["zone"] == "orc" else f"Coord-{row['zone']}"
    text = "; ".join(f"{f['id']} {f['where']}: {f['what']}" for f in findings)
    team.notify(to, "REQUEST", f"{row['wo']}: Stage 3 findings by {reviewer}: {text}. "
                + (f"Its --with set went back at the verdict on {via}. " if via else "")
                + "Nothing landed. Fix it in the same tree and run land again.")
    team.log({"time": now(), "wos": wos, "result": "review findings", "findings": [f["id"] for f in findings]})


def after_landing(team, recs):
    """Close named fixes and register feature rounds for test-writing work after landing."""
    for rec in recs:
        for fid in rec.get("fixes") or []:
            update_finding(team, fid, state="closed", fixed_by=rec["wo"], closed=now())
    if not ra(team)["enabled"]:
        return
    for rec in recs:
        if rec.get("made_by") == "codeteam-land":
            continue
        fr = load_feature(team, feature_of(rec))
        fr["landed"].append({"wo": rec["wo"], "zone": rec["zone"], "hash": rec.get("landed_commit"), "time": now(),
                             "review": "before"})
        save_feature(team, fr)
    features_due(team)


def features_due_locked(team: Team, force: str | None = None) -> list:
    with Lock(team):
        return features_due(team, force=force)


def features_due(team, force=None):
    """Start a review round for every feature that is complete: a feature of one at once; a tagged feature when
    feature-done was said and none of its work orders is open, or none is open and its last landing is older than
    feature_wait_hours. One REQUEST per owner for all features started together."""
    if not ra(team)["enabled"]:
        return []
    wait = ra(team)["feature_wait_hours"] * 3600
    started = []
    for p in sorted((team.dir / "features").glob("*.json")):
        try:
            fr = json.loads(p.read_text())
        except ValueError:
            continue
        todo = unreviewed(fr)
        if not todo:
            continue
        if fr.get("tagged") and fr["feature"] != force:
            if open_tagged(team, fr["feature"]):
                continue
            last = max(dt.datetime.fromisoformat(x["time"]).timestamp() for x in todo)
            if not fr.get("done") and time.time() - last < wait:
                continue
        rnd = {"n": len(fr["rounds"]) + 1, "time": now(), "wos": [x["wo"] for x in todo], "reviewed": {}}
        fr["rounds"].append(rnd)
        save_feature(team, fr)
        started.append((fr, rnd, todo))
    if started:
        notify_owners(team, started)
    return started


def notify_owners(team, started):
    m = team.manifest

    def text(sel):
        lines = []
        for fr, rnd, todo in sel:
            wos = "; ".join(f"{x['wo']} (zone {x['zone']}, {str(x['hash'] or '')[:10]}, "
                            f"passed integration check)" for x in todo)
            lines.append(f"feature {fr['feature']} round {rnd['n']}: {wos}; findings file {findings_path(team, fr['feature'])}")
        return (f"Review after landing ({len(sel)} feature{'s' if len(sel) > 1 else ''}): " + " | ".join(lines) +
                f". Diff of one work order: git -C {team.repo} log --no-merges -p <base>..refs/landed/<wo>. "
                "Read the findings file first; to agree with an "
                f"entry: codeteam-land {m} finding <feature> --same-as <id>. New finding: codeteam-land {m} finding <feature> "
                f"--wo <wo> [--wo <wo2>] --zone <zone> --where <file:line> --severity 1|2|3 --kind <kind> --what <text> "
                f"[--belongs <where it belongs>]. When done with a feature: codeteam-land {m} reviewed <feature>.")

    for o in owners(team):
        extra = ""
        if o == "Nagatha":
            extra = (f" Layer check: codeteam-land {m} layers --feature <feature>. Validation results by commit: "
                     f"{team.dir / 'validation-results.jsonl'}.")
        team.notify(o, "REQUEST", text(started) + extra)


# findings: land/findings/<feature>.json (<change> under v5.5, <wo> for tool findings), a list of entries

def findings_path(team, f):
    return team.dir / "findings" / f"{safe(f)}.json"


class FindingsLock:
    def __init__(self, team):
        (team.dir / "findings").mkdir(exist_ok=True)
        self.p = team.dir / "findings" / ".lock"

    def __enter__(self):
        self.fd = os.open(self.p, os.O_RDWR | os.O_CREAT, 0o644)
        fcntl.flock(self.fd, fcntl.LOCK_EX)

    def __exit__(self, *a):
        os.close(self.fd)


def load_findings(team, f):
    try:
        return json.loads(findings_path(team, f).read_text())
    except (OSError, ValueError):
        return []


def save_findings(team, f, items):
    p = findings_path(team, f)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(items, indent=1) + "\n")
    os.replace(tmp, p)


def find_finding(team, fid):
    f = fid.rsplit("#", 1)[0]
    return next((x for x in load_findings(team, f) if x["id"] == fid), None)


def update_finding(team, fid, **fields):
    f = fid.rsplit("#", 1)[0]
    with FindingsLock(team):
        items = load_findings(team, f)
        for x in items:
            if x["id"] == fid:
                x.update(fields)
        save_findings(team, f, items)


def landed_rec(team, wo):
    p = team.dir / "wo" / f"{wo}.landed.json"
    return json.loads(p.read_text()) if p.exists() else None


def validate_finding(team: Team, a, in_feature: set[str], *, backlog: bool = False) -> None:
    missing = [k for k in ("zone", "where", "severity", "kind", "what") if not getattr(a, k)]
    if not a.wo and not backlog:
        missing.append("wo")
    if missing:
        die("finding needs " + ", ".join(f"--{k}" for k in missing))
    bad = [w for w in a.wo if w not in in_feature]
    if bad:
        die(f"{', '.join(bad)}: not landed work orders of feature {a.feature} ({', '.join(sorted(in_feature))}); "
            "every finding names the work orders it is about")
    if a.zone not in team.zones and a.zone != "orc":
        die(f"unknown zone {a.zone}")


def agree_finding(team: Team, feature: str, fid: str, me: str) -> None:
    with FindingsLock(team):
        items = load_findings(team, feature)
        x = next((x for x in items if x["id"] == fid), None) or die(f"no finding {fid} in {feature}")
        if me != x["by"] and me not in x["also"]:
            x["also"].append(me)
        save_findings(team, feature, items)
    print(f"{fid}: {me} agrees (no new request)")


def notify_finding(team: Team, a, fid: str, me: str) -> None:
    guard = team.c("kong", team.m.get("guard", "Kong"))
    to = team.c("orchestrator", "orc")
    route = f"Route to Coord-{a.zone} as a work order"
    if me == guard and a.kind != "security":
        to = to if a.zone == "orc" else f"Coord-{a.zone}"
        route = "Route as a work order"
    if a.kind == "security":
        route = (f"It holds nothing (rule 12): the work it was found in lands and promotes as normal. Route to "
                 f"Coord-{a.zone} as a fix-forward work order")
    team.notify(to, "REQUEST",
                f"FIX-FORWARD {fid} | zone {a.zone} | work orders {', '.join(a.wo)} | sev {a.severity} {a.kind} | "
                f"{a.where}: {a.what}" + (f" | belongs: {a.belongs}" if a.belongs else "") +
                f" | from {me}. {route}; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}. "
                f"Not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>.")


def cmd_finding(team, a):
    """Store Stage 3 findings silently until verdict; route backlog and feature findings, and every security finding
    (rule 12: it holds nothing), immediately. Under [land] v55 a finding names a published change instead
    (change_finding)."""
    if team.v55:
        return change_finding(team, a)
    me = os.environ.get("CODETEAM_SESSION") or die("set CODETEAM_SESSION to your session name")
    in_feature, pending = finding_work_orders(team, a.feature, a.wo or [], me)
    backlog = backlog_finding(team, a, me)
    if not in_feature and not backlog:
        die(f"feature {a.feature} has no work orders under review (codeteam-land {team.manifest} findings)"
            + lane_review_features(review_records(team), a.wo or [], a.feature))
    if a.same_as:
        agree_finding(team, a.feature, a.same_as, me)
        return
    validate_finding(team, a, in_feature, backlog=backlog)
    with FindingsLock(team):
        items = load_findings(team, a.feature)
        fid = f"{a.feature}#{len(items) + 1}"
        x = {"id": fid, "time": now(), "by": me, "also": [], "feature": a.feature, "wos": a.wo, "zone": a.zone,
             "where": a.where, "severity": a.severity, "kind": a.kind, "what": a.what, "belongs": a.belongs,
             "state": "open", "fixed_by": None, "closed": None, "reason": None}
        items.append(x)
        save_findings(team, a.feature, items)
    if not held_for_verdict(a.wo, pending, x):
        notify_finding(team, a, fid, me)
    print(fid)


def held_for_verdict(wos: list[str], pending: dict[str, dict], finding: dict) -> bool:
    """A finding on work orders all under Stage 3 review waits silently for the reviewer's verdict, which sends them
    back; a security finding never waits (rule 12, D552): it is raised to the orchestrator at once."""
    return bool(wos) and all(wo in pending for wo in wos) and finding_holds(finding)


def finding_work_orders(team: Team, feature: str, wos: list[str],
                        me: str | None = None) -> tuple[set[str], dict[str, dict]]:
    in_feature = {item["wo"] for item in load_feature(team, feature)["landed"]}
    in_feature.update(wo for wo in wos if (rec := landed_rec(team, wo)) and feature_of(rec) == feature)
    rows = review_records(team)
    pending = {wo: row for wo, row in rows.items() if row["state"] == "pending" and row.get("feature", wo) == feature}
    if me:
        # A --with set lands in one step, and its Stage 3 request has the set's commits read together. While the filer
        # still owes a verdict on one member, a finding may name any member, and that verdict sends the whole set
        # back (D390, Orc-Moot #4078: Kong found GLK's classifier wrong, finding refused it, and the set landed).
        for path in entries(team):
            members = json.loads(path.read_text())["wos"]
            if any(rows.get(m, {}).get("state") == "pending" and rows[m]["reviewers"].get(me) == "pending"
                   for m in members):
                pending.update({m: rows[m] for m in members if m in rows and rows[m].get("feature", m) == feature})
    return in_feature | pending.keys(), pending


def backlog_finding(team: Team, a, me: str) -> bool:
    if not a.feature.startswith("v54-backlog-"):
        return False
    zone = a.feature.removeprefix("v54-backlog-")
    p = team.dir / "reviews" / f"backlog-{safe(zone)}.json"
    if not p.exists() or me != team.c("kong", team.m.get("guard", "Kong")):
        return False
    if not a.wo:
        a.wo = []
    if not a.zone:
        a.zone = zone
    return True


def all_findings(team):
    for p in sorted((team.dir / "findings").glob("*.json")):
        try:
            yield from json.loads(p.read_text())
        except ValueError:
            pass


def cmd_findings(team, a):
    """The findings of one feature or published change, or all of them, with --open and --zone filters; under
    [land] v55 the listing of all of them also holds the findings Kong sent back and has not approved since."""
    key = findings_key(team, a.feature)
    items = filtered_findings(load_findings(team, key) if key else list(all_findings(team)), a)
    # A named feature or change has no sent-back findings of its own.
    held = ([] if key else sent_back_open(team, a.zone)) if team.v55 else None
    if a.json:
        print(json.dumps(items if held is None else {"findings": items, "sent_back": held}, indent=1))
        return
    print_findings(items, held)


def cmd_finding_drop(team, a):
    if re.fullmatch(r"slow#\d+", a.id):
        # R-26: a slow-tests follow-up judged not real is dropped like a finding, in slow-tests.json (D476).
        with FindingsLock(team):
            items = drop_slow(load_slow_tests(team), a.id, a.reason, os.environ.get("CODETEAM_SESSION", "?"), now())
            if items is None:
                die(f"no open slow-tests follow-up {a.id} ({slow_tests_path(team)})")
            save_record(slow_tests_path(team), items)
        print(f"{a.id}: dropped")
        return
    find_finding(team, a.id) or die(f"no finding {a.id}")
    update_finding(team, a.id, state="dropped", reason=a.reason, closed=now(),
                   dropped_by=os.environ.get("CODETEAM_SESSION", "?"))
    print(f"{a.id}: dropped")


def cmd_wo_tag(team, a):
    rec = team.wo(a.wo)
    tag_wo(team, rec, a.feature, a.fixes)
    team.save_wo(rec)
    fixed = [*rec.get("fixes", []), *rec.get("slow_fixes", [])]
    print(f"{a.wo}: feature {feature_of(rec)}" + (f"; fixes {', '.join(fixed)}" if fixed else ""))


def cmd_wo_hold(team, a):
    """Mark an open work order as held on purpose, with the ruling or reason, so patrol's STALLED WORK ORDER skips it
    (moot #3921, 2026-11-12: v2-SubstrateTypes carries R-295's HLC MAJOR, kept on its branch by R-340 item 2 and R-341
    item 4 until Bob decides, and woke Orc-Moot every patrol round). --release lifts the mark. With no work order:
    list the held ones. The mark also takes the work order out of patrol's running-lead count (which SERIAL and IDLE
    WITH WORK judge) and out of DEAD LEAD judgement; it can still be pulled, landed or retired."""
    if not a.wo:
        for f in sorted((team.dir / "wo").glob("*.json")):
            if f.name.endswith((".landed.json", ".retired.json")):
                continue
            try:
                rec = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if rec.get("held"):
                print(f"{rec['wo']}  {rec['zone']}  held {rec['held']['at']}: {rec['held']['because']}")
        return
    rec = team.wo(a.wo)
    if a.release:
        if not rec.pop("held", None):
            die(f"{a.wo} is not held", 2)
        team.save_wo(rec)
        print(f"{a.wo}: released; patrol reports it again when it stalls")
        return
    because = (a.because or "").strip() or die("say why with --because (the ruling numbers, or what it waits for)", 2)
    rec["held"] = {"because": because, "at": now()}
    team.save_wo(rec)
    print(f"{a.wo}: held ({because}); patrol skips it until wo-hold {a.wo} --release")


def cmd_feature_done(team, a):
    with Lock(team):
        fr = load_feature(team, a.feature)
        fr["done"] = True
        fr["tagged"] = True
        save_feature(team, fr)
    left = open_tagged(team, a.feature)
    started = [] if left else features_due_locked(team, force=a.feature)
    print(f"feature {a.feature}: done" + (f"; review starts when {', '.join(left)} land" if left else
                                         "; review started" if started else "; nothing landed to review"))


def guard_reviewed(team: Team, name: str, reviewer: str) -> None:
    """Accept a pending Stage 3 verdict, or the guard's per-zone move-over backlog verdict."""
    with Lock(team):
        p = team.dir / "reviews" / f"{safe(name)}.json"
        row = json.loads(p.read_text()) if p.exists() else {}
        if row.get("stage") == 3 and row.get("state") == "pending" and row["reviewers"].get(reviewer) == "pending":
            stage3_verdict(team, p, row, reviewer)
            return
        guard = team.c("kong", team.m.get("guard", "Kong"))
        if reviewer == guard and name.startswith("backlog-") and row.get("state") == "pending" and "to" in row:
            row.update(state="reviewed", reviewed_at=row["to"], by=reviewer, time=now())
            p.write_text(json.dumps(row, indent=1) + "\n")
            print(f"{name}: reviewed at {row['to']} by {reviewer}")
            return
        die(f"{name} is not waiting for a Stage 3 review by {reviewer}")


def guard_ledger(team: Team) -> str | None:
    guard = team.c("kong", team.m.get("guard", "Kong"))
    return team.c("guard_ledger", None) or next(
        (str(d) for d in (team.root / "exchange" / guard / "ledger", team.root / "design" / guard / "ledger") if d.exists()), None)


def review_entry_notice(team: Team, wo: str) -> str:
    if team.lab:
        return "a lab has no promotion, so no document stamp uses a changelog line: write none (D468)"
    ledger = guard_ledger(team)
    if not ledger:
        return "no guard ledger found"
    if Path(os.path.expanduser(ledger), "changelog", f"{wo}.md").exists():
        # The line is published with the documents, so the team's after step judges it (moot #3980: a line naming
        # `docs/_public` failed `make public-docs` and held every stamp).
        after = (team.cfg.get("docs") or {}).get("after")
        return ("your changelog line is the entry when a promotion stamps its documents"
                + (f"; it is published with them and must pass `{after}`" if after else ""))
    return (f"no changelog/{wo}.md in {ledger}: a promotion that stamps its documents uses "
            "the work order's first commit subject")


def cmd_reviewed(team, a):
    """Stage 3 reviewers finish work orders; the guard finishes backlogs; feature owners finish rounds. Under [land] v55
    a reviewer after publish records its review of a published change (change_reviewed)."""
    if team.v55:
        return change_reviewed(team, a)
    me = os.environ.get("CODETEAM_SESSION") or die("set CODETEAM_SESSION to your session name")
    p = team.dir / "reviews" / f"{safe(a.feature)}.json"
    row = json.loads(p.read_text()) if p.exists() else {}
    if me == team.c("kong", team.m.get("guard", "Kong")) or (row.get("stage") == 3 and me in row["reviewers"]):
        guard_reviewed(team, a.feature, me)
        return
    if me not in owners(team):
        die(f"{me} is not a feature reviewer")
    with Lock(team):
        fr = load_feature(team, a.feature)
        if not fr["rounds"]:
            die(f"feature {a.feature} has no review round")
        rnd = fr["rounds"][-1]
        rnd["reviewed"][me] = now()
        save_feature(team, fr)
    print(f"feature {a.feature} round {rnd['n']}: reviewed by {me}")


def cmd_doc_fix(team: Team, a) -> None:
    """A pending Stage 3 reviewer commits its comment and doc fixes, and its test moves into integration or validation,
    in the work order's tree onto the reviewed tip, which moves in every record under one Lock: Stage 2 stands,
    nothing rebuilds or tests, the review stays pending (D574; Bob via creator #4750: "Only changes to code go back
    through the entire process."). Under the same Lock the queue entry owes the integration step for the tests moved
    into integration and the record keeps the moves (D576)."""
    me = os.environ.get("CODETEAM_SESSION")
    row_path = team.dir / "reviews" / f"{safe(a.wo)}.json"
    with Lock(team):
        row = json.loads(row_path.read_text()) if row_path.exists() else None
        reason = doc_fix_reviewer(row, me)
        if reason:
            die(reason)
        try:
            message = doc_fix_message(a.message, me)
        except ValueError as e:
            die(f"{a.wo}: {e}")
        rec = team.wo(a.wo)
        records = doc_fix_records(team, rec, row_path, row)
        old = rec["tip"]
        try:
            doc_fix_move_tip(copy.deepcopy(rec), copy.deepcopy(records), old, "0" * 40, [])
        except ValueError as e:
            die(f"{a.wo}: its records do not hold {old[:10]} as its tip ({e}); run land again")
        new, changed, moves = doc_fix_commit(team, rec, message)
        doc_fix_move_tip(rec, records, old, new, changed)
        doc_fix_owe_moves(team, rec, records[0][1], moves)
        team.save_wo(rec)
        for path, record in records:
            save_record(path, record)
        git(rec["tree"], "read-tree", new)
        git(rec["tree"], "update-index", "-q", "--refresh")
    print(f"{a.wo}: doc-fix {new[:10]} committed; the tip moved, Stage 2 stands, the review stays pending.\n"
          f"  read it: git -C {rec['tree']} show {new}\n  then: codeteam-land {team.manifest} reviewed {a.wo}")


def doc_fix_records(team: Team, rec: dict, row_path: Path, row: dict) -> list[tuple[Path, dict]]:
    """The records besides the work order's own that hold its tip, as (path, record): its queue entry first, its
    review row second, then its set partners' review rows (a missing partner row is skipped). Read before the commit,
    so a missing queue entry stops doc-fix with nothing changed."""
    entry_file = entry_path(team, rec["wo"]) or die(f"{rec['wo']}: no queue entry holds it; run land again")
    partners = [team.dir / "reviews" / f"{safe(o['wo'])}.json" for o in row.get("with", [])]
    return [(entry_file, json.loads(entry_file.read_text())), (row_path, row),
            *((p, json.loads(p.read_text())) for p in partners if p.exists())]


def doc_fix_move_tip(rec: dict, records: list[tuple[Path, dict]], old: str, new: str, changed: list[str]) -> None:
    """move_doc_fix_tip over rec and doc_fix_records' records: the entry, the review row, the partners' rows."""
    move_doc_fix_tip(rec, records[0][1], records[1][1], [r for _, r in records[2:]], old, new, changed)


def doc_fix_owe_moves(team: Team, rec: dict, entry: dict, moves: list[dict]) -> None:
    """doc-fix's test moves on its queue entry (owe_member_moves) and on rec["moved_tests"] (D576). A record that
    skipped its build carries the test-move label instead of its docs-only or comment-only one, so its landing still
    counts as a building landing for rechecks (intervening_landings); a building record gets no label."""
    if moves:
        owe_member_moves(team, entry, rec, moves)
        rec["moved_tests"] = rec.get("moved_tests", []) + moves
        if rec.get("no_build"):
            rec["no_build"] = moves_label(rec["moved_tests"])


def doc_fix_commit(team: Team, rec: dict, message: str) -> tuple[str, list[str], list[dict]]:
    """Commit the tree's uncommitted changes, new files included, onto its reviewed tip: the new commit, the files
    it changed and its test moves (doc_fix_facts). The delta is staged in a copy of the tree's index in a temporary
    folder, so a refusal leaves the tree's files, index and HEAD as they were. The refusal keeps doc_fix_refusal's
    reason first and adds doc_fix_crew_refusal's whenever crew documents are in the tree, which names every file left
    uncommitted. The branch moves by compare-and-swap from the tip; the caller saves the records, then reads the real
    index from the new commit, whose files are the tree's files."""
    tree = rec["tree"]
    with tempfile.TemporaryDirectory(prefix="doc-fix-") as scratch:
        index = Path(scratch) / "index"
        real = Path(tree) / out(tree, "rev-parse", "--git-path", "index")
        if real.exists():
            shutil.copyfile(real, index)
        written, facts = doc_fix_facts(team, rec, dict(os.environ, GIT_INDEX_FILE=str(index)))
        reason = "\n".join(r for r in (doc_fix_refusal(facts), doc_fix_crew_refusal(facts)) if r is not None)
        if reason:
            die(reason)
        (Path(scratch) / "message").write_text(message)
        new = out(tree, "commit-tree", written, "-p", rec["tip"], "-F", str(Path(scratch) / "message"))
    git(tree, "update-ref", "-m", "codeteam-land doc-fix", f"refs/heads/{rec['branch']}", new, rec["tip"])
    return new, facts["changed"], facts["moves"]


def doc_fix_facts(team: Team, rec: dict, env: dict) -> tuple[str, dict]:
    """The tree object the tree's files would commit as, staged with `add -A` in the index file env names, and
    doc_fix_refusal's facts about its delta from HEAD: D412's detector (diff_code_files) less the test moves into
    integration or validation (diff_test_moves), then the code-read documents (code_read_docs), as "code"; the
    documents that take the request crew (doc_fix_crew_docs) as "crew"; every test move as "moves", the paths of the
    moves into unit as "unit_moves" (D576), the zone's walls, and whether the team runs branch flow v5.5 as "v55"
    (a team without the attribute is v5.4)."""
    tree, branch = rec["tree"], rec["branch"]
    git(tree, "add", "-A", env=env)
    written = git(tree, "write-tree", env=env).stdout.strip()
    delta = diff_code_files(tree, "HEAD", written, team.c("docs_only_suffixes", [".md"]))
    found = delta and diff_test_moves(tree, "HEAD", written, delta[1], team.c("test_globs", []))
    if found is None:
        die(f"{rec['wo']}: git diff HEAD {written} failed in {tree}", 1)
    merging = git(tree, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
    head_ref = git(tree, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    return written, {"wo": rec["wo"], "branch": branch, "on_branch": head_ref == f"refs/heads/{branch}" and not merging,
                     "head": out(tree, "rev-parse", "HEAD"), "tip": rec["tip"], "changed": delta[0],
                     "outside": outside_walls(team, rec, delta[0]),
                     "code": found[1] + code_read_docs(team, delta[0]), "crew": doc_fix_crew_docs(team, delta[0]),
                     "moves": found[0],
                     "unit_moves": [move["path"] for move in found[0] if move["group"] == "unit"],
                     "v55": getattr(team, "v55", False) is True}


def cmd_first_time(team, a):
    """Report prior recorded gate failures and findings or reverts within N days of landing; otherwise wait N days."""
    days = a.days if a.days is not None else ra(team)["first_time_days"]
    rows = [json.loads(l) for l in (team.dir / "landed.log").read_text().splitlines() if l.strip()]
    finds = list(all_findings(team))
    res = []
    for r in rows:
        if not r.get("hash") or len(r.get("wos", [])) != 1 or r["wos"][0].startswith(("docs-", "revert-")):
            continue
        w = r["wos"][0]
        t = dt.datetime.fromisoformat(r["time"]).timestamp()
        if a.since and r["time"] < a.since:
            continue
        before = [x for x in rows if x.get("wos") == [w] and x.get("result") and x["time"] < r["time"]]
        gate = sum(x["result"] == "the gate failed" for x in before)
        fs = [x["id"] for x in finds if w in x["wos"] and x["state"] != "dropped"
              and dt.datetime.fromisoformat(x["time"]).timestamp() - t <= days * 86400]
        rev = [x for x in rows if x.get("hash") and x.get("wos") == [f"revert-{w}"]
               and dt.datetime.fromisoformat(x["time"]).timestamp() - t <= days * 86400]
        bad = gate or fs or rev
        state = "no" if bad else "pending" if time.time() - t < days * 86400 else "yes"
        res.append({"wo": w, "zone": r.get("zone"), "feature": r.get("feature") or w, "landed": r["time"],
                    "review": r.get("review"), "gate_failures": gate, "findings": fs,
                    "reverted": bool(rev), "first_time": state})
    if a.json:
        print(json.dumps(res, indent=1))
        return
    for x in res:
        print(f"{x['first_time']:7} {x['wo']}  zone {x['zone']}  landed {x['landed'][:16]}  review {x['review']}  "
              f"gate {x['gate_failures']} findings {len(x['findings'])} reverted {x['reverted']}")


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


def cmd_layers(team, a):
    """The layer violations at a ref (default landing; integration under [land] v55, where land-change lands on
    integration and there is no landing branch); with --feature, those its latest round added; with --change
    ([land] v55), those the published change added, with the dependency manifests read at its commit and its parent
    only (it wins over --ref and --feature), the text naming the change and --json's ref its commit. Under --change
    each side's order comes from the team manifest at its own commit, or from the disk copy for both sides when the
    manifest is outside the repo; a side whose manifest is in the repo but absent at its commit has no order and no
    violations, so a parent without it makes every violation at the commit new. No order prints a text line, even
    with --json."""
    commit = None
    if a.change:
        order, commit, ref, found = change_layer_changes(team, a.change)
        if not order:
            print(f"no [layers] order in {team.manifest} at {commit}: nothing to check")
            return
    else:
        ref = a.ref or (team.integration if team.v55 else team.landing)
        order, found = layer_violations(team, ref)
        if a.feature:
            ref, found = feature_layer_changes(team, a.feature, ref, found)
    if not order:
        print(f"no [layers] order in {team.manifest}: nothing to check")
        return
    if a.json:
        print(json.dumps({"ref": out(team.repo, "rev-parse", commit or ref), "order": order, "violations": found}, indent=1))
    else:
        for v in found:
            print(f"LAYER {v['from']} ({v['from_layer']}) depends on {v['to']} ({v['to_layer']}): {v['manifest']}")
        print(f"layers: {len(found)} violation{'s' if len(found) != 1 else ''} at {ref} (order: {' < '.join(order)})")
    sys.exit(1 if found else 0)


def feature_layer_changes(team: Team, feature: str, ref: str, found: list[dict]) -> tuple[str, list[dict]]:
    fr = load_feature(team, feature)
    wos = fr["rounds"][-1]["wos"] if fr["rounds"] else [row["wo"] for row in fr["landed"]]
    hashes = [row["hash"] for row in fr["landed"] if row["wo"] in wos and row.get("hash")]
    if not hashes:
        die(f"feature {feature} has no landed work order with a hash")
    first = min(hashes, key=lambda h: int(out(team.repo, "rev-list", "--count", h)))
    _, before = layer_violations(team, f"{first}^")
    key = lambda violation: (violation["from"], violation["to"], violation["manifest"].rsplit(":", 1)[0])
    old = {key(violation) for violation in before}
    return f"{ref} (new since {first[:10]}^, feature {feature})", [violation for violation in found if key(violation) not in old]


def landing_conflict(team: Team, p: Path, recs: list[dict], files: list[str], conflicting_wo: str,
                     landed_wos: list[str]) -> int:
    """Keep the trees and send the set back; resolution waits for proven integration, except in a lab, where the
    conflicting work is already on the base and the lead merges it at once (a lab never promotes; D468)."""
    p.unlink()
    for rec in recs:
        rec.pop("queued", None)
        team.save_wo(rec)
        bounce = team.dir / "wo" / f"{rec['wo']}.bounce.txt"
        if rec["wo"] == conflicting_wo:
            bounce.write_text("\n".join(files) + "\n")
            text = (f"{rec['wo']} did not land: conflict in {', '.join(files)} with landed work orders "
                    f"{', '.join(landed_wos) or '(none recorded)'}. "
                    + (f"They are on {team.integration} already: merge {team.integration} now (wo-pull {rec['wo']}), "
                       "resolve in the same work order tree and run land again." if team.lab else
                       "Do not merge landing: wait until those are promoted, "
                       "then merge integration, resolve in the same work order tree and run land again."))
        else:
            text = (f"{rec['wo']} did not land: the set was sent back because {conflicting_wo} conflicted. "
                    f"Once {conflicting_wo} is resolved, run land again with the set.")
            bounce.write_text(text + "\n")
        team.notify(team.c("orchestrator", "orc") if rec["zone"] == "orc" else f"Coord-{rec['zone']}", "NOTE", text)
    team.log({"time": now(), "wos": [rec["wo"] for rec in recs], "result": "conflict"})
    print(f"{', '.join(rec['wo'] for rec in recs)}: conflict in " + ", ".join(files))
    return CONFLICT


def conflicting_landings(team: Team, base: str, old: str, files: list[str],
                         tips: Iterable[str] = ()) -> list[str]:
    return [wo for wo, changed in intervening_landings(team, base, old, tips=tips)
            if set(changed).intersection(files)]


def intervening_landings(team: Team, base: str, old: str, builds: bool = False,
                         tips: Iterable[str] = ()) -> list[tuple[str, list[str]]]:
    """Landings ancestral to landing but absent from the proven Stage 2 base and the tips can invalidate checked zones.
    builds: leave out a comment-only landing, whose whole diff (merges included) changed no code a build sees (D412).
    A docs-only one stays, and overlapping() drops its documents, so code a merge brought still counts.
    tips: the work orders' tips; a landing already in one was in the tree Stage 2 tested, so it is no overlap (D563)."""
    p = team.dir / "landed.log"
    found = []
    held = (base, *tuple(tips))
    for line in p.read_text().splitlines() if p.exists() else []:
        row = json.loads(line)
        if builds and str(row.get("no_build", "")).startswith("comment-only"):
            continue
        h = row.get("hash")
        if not h or merged_landing(lambda *a: git(team.repo, *a, check=False), h, held):
            continue
        if git(team.repo, "merge-base", "--is-ancestor", h, old, check=False).returncode:
            continue
        first, last = row["range"].split("..")
        files = out(team.repo, "diff", "--name-only", first, last).splitlines()
        found.extend((wo, files) for wo in row["wos"])
    return found


def member_bookkeeping(team: Team, rec: dict, row: dict) -> None:
    # A bookkeeping error is recorded, not a reason to undo code that has landed.
    if not (rec.get("made_by") == "codeteam-land" and rec["wo"].startswith("docs-stamp-")):
        try:
            docs_pass(team, row, rec)
        except Exception as ex:
            team.log({"time": now(), "wos": [rec["wo"]], "docs_pass_error": f"{type(ex).__name__}: {ex}"})
    if row["recheck"]:
        try:
            for fid in rec.get("fixes") or []:
                update_finding(team, fid, state="closed", fixed_by=rec["wo"], closed=now())
        except Exception as ex:
            team.log({"time": now(), "after_landing_error": f"{type(ex).__name__}: {ex}"})
    try:
        close_slow_followups(team, rec, now())
    except Exception as ex:
        team.log({"time": now(), "wos": [rec["wo"]], "slow_tests_error": f"{type(ex).__name__}: {ex}"})


def landing_bookkeeping(team: Team, recs: list[dict], rows: list[dict]) -> None:
    for rec, row in zip(recs, rows):
        member_bookkeeping(team, rec, row)
    if not rows[0]["recheck"]:
        try:
            # Register every member before feature completion can start a review round.
            after_landing(team, recs)
        except Exception as ex:
            team.log({"time": now(), "after_landing_error": f"{type(ex).__name__}: {ex}"})


def cleanup_landing(team: Team, rec: dict, tip: str) -> None:
    """Delete the landed member's branch only while it points at tip (the queued tip that landed), then its tree."""
    lane_cleanup_landing(team, rec, tip, git=git, branch_head=lane_branch_head, session_of=zone_session, now=now)


def merge_landing_member(team: Team, base: str, old: str, rec: dict, tip: str) -> tuple[str | None, list[str]]:
    merged = git(team.repo, "merge-tree", "--write-tree", "--name-only", old, tip, check=False)
    if merged.returncode == 1:
        # merge-tree separates the tree and conflict paths from its explanatory messages with a blank line.
        return None, merged.stdout.split("\n\n", 1)[0].splitlines()[1:]
    if merged.returncode:
        die(f"merge-tree failed: {merged.stdout}{merged.stderr}", 1)
    env = dict(os.environ, GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    commit = git(team.repo, "commit-tree", merged.stdout.splitlines()[0], "-p", old, "-p", tip, "-m",
                 landing_message(rec["wo"], rec["zone"], out(team.repo, "log", "--format=%s",
                                 f"{base}..{tip}")), env=env).stdout.strip()
    return commit, []


def landing_recheck(team: Team, entry: dict, old: str, tip: str) -> bool:
    landings = intervening_landings(team, entry["base"], old, builds=True, tips=[t for _, t in entry_members(entry)])
    overlaps = overlapping(team.zones, landings, entry["zones"], team.c("docs_only_suffixes", [".md"]))
    if not overlaps:
        return False
    row = recheck_row(tip, entry["wo"], overlaps, entry["zones"], now())
    row["files"] = out(team.repo, "diff", "--name-only", old, tip).splitlines()    # the test roots it changed
    if len(entry_members(entry)) > 1:
        row["set"] = [wo for wo, _ in entry_members(entry)]
    with open(team.dir / "recheck.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")
    return True


def record_landing_members(team: Team, entry: dict, old: str, recs: dict[str, dict],
                           commits: list[tuple[str, str]], recheck: bool) -> list[dict]:
    rows = []
    tips = dict(entry_members(entry))
    whole = [wo for wo, _ in entry_members(entry)]
    for wo, commit in commits:
        rec = recs[wo]
        git(team.repo, "update-ref", f"refs/landed/{wo}", tips[wo])
        rec["stage2"] = keep_stage2_records(team.dir, wo, rec.get("stage2", []))     # before cleanup removes the tree
        cleanup_landing(team, rec, tips[wo])
        rec["landed_commit"] = commit
        row = {"time": now(), "wos": [wo], "zone": rec["zone"], "hash": commit, "range": f"{old}..{commit}",
               "base": entry["base"], "zones": entry["zones"], "recheck": recheck, "review": "before", "stage2": rec.get("stage2", []),
               "feature": feature_of(rec), "fixes": rec.get("fixes") or []}
        if len(whole) > 1:
            row["set"] = whole              # only the set's last commit holds all of it (D368)
        if rec.get("no_build"):
            row["no_build"] = rec["no_build"]   # 'comment-only: no build, no tests' (D412)
        rec["landed_base"] = entry["base"]
        rec["landed_at"] = row["time"]
        team.save_wo(rec)
        team.wo_file(wo).rename(team.wo_file(wo).with_suffix(".landed.json"))
        team.log(row)
        rows.append(row)
        old = commit
        print(f"landed {wo} at {commit[:10]}" + (f" ({row['no_build']})" if row.get("no_build") else ""))
    return rows


def land_entry(team: Team, p: Path) -> int:
    """Stage 4 under Lock: merge reviewed members, compare-and-move landing once, then record and clean up. An entry
    whose members' branches moved past their queued tips is held and REFUSED before any merge (merging the queued
    tips would leave the later commits unlanded); each moved member's zone gets one NOTE. A branch that moves after
    that check keeps its branch and tree (cleanup_landing)."""
    entry = json.loads(p.read_text())
    # advance_queue holds a moved owed entry first; the hold here catches a lone entry and a move during a batch run.
    if lane_entry_refused(p, entry, entry_current, lambda q: set_aside_entry(team, q),
                          lambda q, e: lane_hold_moved(team, q, e, entry_members(e), zone_session, lane_branch_head)):
        return REFUSED
    members = entry_members(entry)
    recs = {wo: team.wo(wo) for wo, _ in members}
    refusal = v54_orc_refusal(team, [wo for wo, _ in members])
    if refusal:                         # set aside, so advance_queue does not pick the entry again
        set_aside_entry(team, p)
        print(refusal, file=sys.stderr)
        return REFUSED
    holders = integration_holders(team)
    if any(not team.lab or Path(h).resolve() != team.repo for h in holders):
        die(f"landing or integration is checked out in {', '.join(holders)}; only the landing tool moves them")
    old = out(team.repo, "rev-parse", f"refs/heads/{team.landing}")
    commits, files, conflict = merge_chain(old, members,
        lambda cur, wo, tip: merge_landing_member(team, entry["base"], cur, recs[wo], tip))
    if conflict is not None:
        return landing_conflict(team, p, list(recs.values()), files, conflict,
                                conflicting_landings(team, entry["base"], old, files, [dict(members)[conflict]]))
    if not move_landing(team, commits[-1][1], old):
        return REFUSED
    p.unlink()                          # landing moved: cleanup errors must not queue these tips again
    recheck = landing_recheck(team, entry, old, commits[-1][1])
    rows = record_landing_members(team, entry, old, recs, commits, recheck)
    landing_bookkeeping(team, list(recs.values()), rows)
    return 0


def tell_bob(team, title, body):
    """A herdr notice for Bob ([land].bob_notify overrides: a command with {title} and {body})."""
    tmpl = team.c("bob_notify", None)
    if tmpl:
        spawn(tmpl.format(title=shlex.quote(title), body=shlex.quote(body)))
        return
    env = dict(os.environ, HERDR_SESSION=team.m.get("v2", {}).get("herdr_session", "codeteam"))
    spawn(" ".join(shlex.quote(x) for x in ["herdr", "notification", "show", title, "--body", body, "--sound", "request"]),
          env=env)


def clean_idle(team):
    """A work order tree with no commit and no edit for [land].idle_hours (6) gets `make zone-clean` once; it builds
    again through the caches when its lead comes back."""
    limit = float(team.c("idle_hours", 6)) * 3600
    for f in (team.dir / "wo").glob("*.json"):
        if f.name.endswith(".landed.json"):
            continue
        try:
            rec = json.loads(f.read_text())
        except (FileNotFoundError, ValueError):      # landed or retired since the listing, or being written (D442)
            continue
        tree = Path(rec["tree"])
        if rec.get("cleaned") or not tree.is_dir():
            continue
        head = git(tree, "log", "-1", "--format=%ct", check=False)
        if head.returncode:
            # Not a git work tree: skipped, and told to the orchestrator once (codeteam-jj #4406, D497: a folder
            # left holding only .codegraph/ made this call end queue-run, and launchd restarted it into the same exit).
            if not rec.get("not_a_git_tree"):
                rec["not_a_git_tree"] = now()
                team.save_wo(rec)
                team.notify(team.c("orchestrator", "orc"), "NOTE",
                            f"Work order {rec.get('wo', f.stem)}: its tree {tree} is not a git work tree "
                            f"({(head.stderr or head.stdout).strip()[:160]}), so the landing runner's idle clean "
                            "skips it. Move the folder aside, or retire the work order.")
            continue
        last = float(head.stdout.strip() or 0)
        # Newest edit: the files git sees as changed (ignored build output excluded), never a walk of the tree
        # (problem 27, 2026-11-08: moot's migrated request trees took 3 h 20 min to walk and held every landing).
        newest = 0.0
        st = git(tree, "status", "--porcelain", "--untracked-files=all", check=False)
        for line in st.stdout.splitlines()[:5000]:
            try:
                newest = max(newest, (tree / line[3:].split(" -> ")[-1].strip('"')).stat().st_mtime)
            except OSError:
                newest = time.time()
        if time.time() - max(last, newest) > limit and any((tree / d).exists() for d in BUILD_OUTPUT_DIRS):
            env = dict(os.environ, MAKEFILES=str(HERE.parent / "zone" / "zone.mk"), CODETEAM_HOME=str(HERE.parent))
            subprocess.run(["make", "--no-print-directory", "zone-clean"], cwd=tree, env=env, capture_output=True)
            rec["cleaned"] = now()
            team.save_wo(rec)


def halted(team):
    return (team.root / "team" / "HALTED").exists()


def cmd_validate_suite(team: Team, a) -> None:
    """Run zone and repo validation tests at class full, without a separate compile batch."""
    tree = Path.cwd()
    steps = [step for zone in sorted(team.zones)
             for step in zone_tests(team, tree, zone, "full", group="validation")]
    steps.extend(repo_test_steps(tree, team.c("validation_tests", "tests/validation"), "validation", "full",
                                 str(HERE / "zone-tool")))
    window = float(os.environ.get("CODETEAM_HANG_WINDOW", "600"))
    ok = run_with_heartbeat(tree, steps, team_env(team, "validation"), window / 4, threading.Event())
    sys.exit(0 if ok else 1)


def run_with_heartbeat(tree: Path, steps: list[tuple[str, str]], env: dict[str, str], interval: float,
                       stop: threading.Event) -> bool:
    """Run the steps, flushing each one's summary as it ends and a `waiting:` line every interval while any is pending.

    land-check kills the suite when its log stops growing for CODETEAM_HANG_WINDOW and its process tree is idle. A
    step's `zone-tool job submit --wait 0` prints nothing until its job ends, and the job runs in the build queue's
    process tree, not the suite's, so a long queued or running step would look hung without the heartbeat. Its lines
    start with `waiting:` and so never match validation_tests' step pattern."""
    pending = [name for name, _ in steps]
    lock = threading.Lock()

    def finished(result: dict) -> None:
        with lock:
            pending.remove(result["name"])
            print("\n".join(step_lines(result)), flush=True)

    def beat() -> None:
        started = time.monotonic()
        while not stop.wait(interval):
            with lock:
                if not pending:
                    return
                print(f"waiting: {', '.join(pending)} ({time.monotonic() - started:.0f} s)", flush=True)

    heartbeat = threading.Thread(target=beat, daemon=True)
    heartbeat.start()
    try:
        ok, _ = run_steps(tree, steps, env, on_result=finished)
    finally:
        stop.set()
        heartbeat.join()
    return ok

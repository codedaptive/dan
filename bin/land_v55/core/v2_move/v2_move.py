# The v2 move section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-5).
# Over 150 lines until land-5 splits it into one file per symbol: land-2 moved the section whole.

# ---------------------------------------------------------------- moving a v2 team over (spec §11)

def v2_layout(team):
    """What a v2 team has: the exchange branch, the lane branches, and every worktree sorted by its v2 role."""
    ex = team.exchange
    prefix = team.m.get("lane_branch_prefix", "lane/")
    wts, cur = [], {}
    for line in out(team.repo, "worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if cur:
                wts.append(cur)
            cur = {}
        elif line.startswith("worktree "):
            cur["path"] = line[9:]
        elif line.startswith("branch "):
            cur["branch"] = line[7:].replace("refs/heads/", "", 1)
    root = str(team.root) + "/"
    kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
    for w in wts:
        if Path(w["path"]).resolve() == team.repo:
            kinds["other"].append(w)             # the base checkout: never retired
            continue
        rel = w["path"][len(root):] if w["path"].startswith(root) else None
        b = w.get("branch", "")
        if b == ex:
            kinds["exchange"].append(w)
        elif b == team.integration:
            kinds["integration"].append(w)
        elif b.startswith(prefix) and rel and rel.startswith("workcrews/"):
            kinds["lane"].append(w)
        elif rel and ("/requests/" in rel or (rel.startswith("workcrews/") and b.startswith("unit/"))):
            w["zone"] = rel.split("/")[1]       # a lead's request worktree, or a v1 unit worktree
            kinds["request"].append(w)
        elif rel and (rel.startswith("land/") or rel.startswith("wo/")):
            continue
        else:
            kinds["other"].append(w)
    lanes = [b[len(prefix):] for b in out(team.repo, "for-each-ref", "--format=%(refname:short)",
                                           f"refs/heads/{prefix}").splitlines() if b]
    return ex, prefix, kinds, lanes


def unpushed(team, ex, branch):
    """Files a v2 lane branch changes that are not on exchange: the lane's diff since its last merge with exchange
    (push-up squashed its earlier commits onto exchange and merged exchange back, so those are not counted)."""
    base = out(team.repo, "merge-base", ex, branch)
    return [f for f in out(team.repo, "diff", "--name-only", base, branch).splitlines() if f]


REVERT_SUBJECT = re.compile(r"^revert\((?P<zone>[^)]+)\): take (?P<sha>[0-9a-f]{7,40}) off exchange")


def exchange_reverts(team, ex):
    """[(revert sha, zone, reverted sha)] for the commits on exchange, not on integration before adopt (or anywhere
    on exchange's first-parent line after it), that took unfinished work off exchange before the move (moot R-343:
    subject `revert(<zone>): take <sha> off exchange ...`; [land] revert_pattern overrides)."""
    rx = re.compile(team.c("revert_pattern", REVERT_SUBJECT.pattern))
    out_ = []
    for line in out(team.repo, "log", "--first-parent", "--format=%H %s", ex, "-n", "400").splitlines():
        sha, subj = line.split(" ", 1)
        m = rx.match(subj)
        if m:
            out_.append((sha, m["zone"], m["sha"]))
    return out_


def archive_stashes(team):
    """Every stash (the repository's one stash list, shared by its worktrees) kept as refs/archive/v2/stash/<n>
    before anything is retired: nothing in progress is lost (Bob, 2026-11-07). The stash list itself is left."""
    n = 0
    for i, sha in enumerate(out(team.repo, "stash", "list", "--format=%H").splitlines()):
        git(team.repo, "update-ref", f"refs/archive/v2/stash/{i}", sha)
        n += 1
    return n


def cmd_migrate(team, a):
    ex, prefix, kinds, lanes = v2_layout(team)
    common = Path(out(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    ex_tip = out(team.repo, "rev-parse", ex)
    if a.step == "plan":
        it = out(team.repo, "rev-parse", team.integration)
        green = [r for r in results(team) if r["hash"] == ex_tip]
        print(f"exchange {ex} at {ex_tip[:10]}; integration at {it[:10]}; "
              f"{out(team.repo, 'rev-list', '--count', f'{team.integration}..{ex}')} commits on exchange not on integration; "
              f"{out(team.repo, 'rev-list', '--count', f'{ex}..{team.integration}')} on integration not on exchange")
        print(f"step 2 (validation tier on exchange's tip): {green[-1]['result'] if green else 'not run'}")
        for c in dict.fromkeys(out(team.repo, "rev-list", "--no-merges", f"{ex}..{team.integration}").split() +
                               out(team.repo, "rev-list", "--no-merges", f"{ex}..{team.m.get('base', 'main')}").split()):
            print(f"  on integration or base, not on exchange (put it on exchange before adopt): "
                  f"{out(team.repo, 'log', '-1', '--format=%h %s', c)}")
        print(f"\nlanes with finished, unpushed work (step 4: each becomes a work order tree):")
        n = 0
        for lane in lanes:
            files = unpushed(team, ex, prefix + lane)
            if files:
                n += 1
                print(f"  {lane}: {len(files)} file(s)")
        print(f"  ({n} of {len(lanes)} lanes)")
        print(f"\nrequest worktrees (step 5: registered as work orders in progress): {len(kinds['request'])}")
        dirty = [w for w in kinds["request"] if out(w["path"], "status", "--porcelain", "--untracked-files=no")]
        print(f"  with uncommitted changes: {len(dirty)}")
        print(f"\nretired at step 6: {len(kinds['lane'])} standing lane worktrees, {len(kinds['exchange'])} exchange, "
              f"{len(kinds['integration'])} integration worktree(s); their branches kept under refs/archive/v2/")
        dl = [w for w in kinds["lane"] + kinds["exchange"] + kinds["integration"]
              if out(w["path"], "status", "--porcelain", "--untracked-files=no")]
        for w in dl:
            print(f"  has uncommitted changes (a human decides): {w['path']}")
        rv = exchange_reverts(team, ex)
        print(f"\nunfinished work reverted off exchange, back as work orders (reverts step): {len(rv)}")
        for sha, zone, orig in rv:
            print(f"  {zone}: {orig[:10]} (reverted in {sha[:10]})")
        stashes = [l for l in out(team.repo, "stash", "list", "--format=%gd").splitlines() if l]
        print(f"\nstashes kept as archived branches at retire: {len(stashes)}")
        if kinds["other"]:
            print(f"\nleft alone ({len(kinds['other'])}): " + ", ".join(w["path"] for w in kinds["other"][:8]))
        return
    if a.step == "check":
        r = alpha_check(team, alpha_cfg(team) or die("no [land.alphallm] in the manifest"), ex_tip)
        print(json.dumps(r))
        sys.exit(0 if r["result"] == "pass" else 1)
    if a.step == "adopt":
        if a.force_unchecked and os.environ.get("CODETEAM_LAND_DRYRUN") != "1":
            die("--force-unchecked is for the throwaway dry run only (CODETEAM_LAND_DRYRUN=1)")
        known = None
        docs_sfx = tuple(team.c("docs_only_suffixes", [".md"]))

        def docs_since_pass():      # the gate's own rule: a docs-only change runs no build and no tests
            for r in reversed(results(team)):
                if r["result"] == "pass" and r["hash"] != ex_tip and \
                        git(team.repo, "merge-base", "--is-ancestor", r["hash"], ex_tip, check=False).returncode == 0:
                    files = out(team.repo, "diff", "--name-only", r["hash"], ex_tip).split()
                    if files and all(f.endswith(docs_sfx) for f in files):
                        return r["hash"]
            return None
        if not (a.force_unchecked or any(r["hash"] == ex_tip and r["result"] == "pass" for r in results(team))
                or docs_since_pass()):
            red = next((r for r in reversed(results(team)) if r["hash"] == ex_tip and r["result"] == "fail"), None)
            failing = sorted(set(re.findall(r"FAILED ZONES:([^|]*)", (red or {}).get("tail", ""))[-1].split())) \
                if red and "FAILED ZONES:" in red.get("tail", "") else []
            log = Path.home() / "land-check-logs" / f"{ex_tip}.log"
            if red and not failing and log.exists():     # a suite with no zone summary (codegraph's vitest): its test files
                plain = re.sub(r"\x1b\[[0-9;]*m", "", log.read_text(errors="replace"))
                failing = sorted(set(re.findall(r"FAIL\s+(?:\w+\s+)?(\S+?\.(?:test|spec)\.[cm]?[jt]sx?)\b", plain)))
            allowed = set(a.known_failing or [])
            if not (red and failing and allowed and set(failing) <= allowed):
                die(f"exchange's tip {ex_tip[:10]} has no passing validation-tier run (migrate check)"
                    + (f"; failing: {' '.join(failing)}" if failing else "")
                    + ("; --known-failing must name every failing zone" if allowed else "") + "; it is not adopted")
            known = failing                          # Bob's named exception: adopted red, never marked green
        base_ref = team.m.get("base", "main")
        # The check, the move and its record share one lock so no tool move lands between them and the queue's guard
        # never sees integration moved unrecorded; the swap below refuses a move by anything that ignores the lock (jj).
        with Lock(team):
            old = out(team.repo, "rev-parse", f"refs/heads/{team.integration}")
            behind = list(dict.fromkeys(out(team.repo, "rev-list", "--no-merges", f"{ex_tip}..{old}").split() +
                                        out(team.repo, "rev-list", "--no-merges", f"{ex_tip}..{base_ref}").split()))
            ex_tree = out(team.repo, "rev-parse", f"{ex_tip}^{{tree}}")

            def already_on_exchange(c):   # merging it into exchange's checked tip changes nothing
                r = git(team.repo, "merge-tree", "--write-tree", ex_tip, c, check=False)
                return r.returncode == 0 and r.stdout.split()[0] == ex_tree
            lost = [c for c in behind if not already_on_exchange(c)]
            if lost:
                die(f"integration or {base_ref} has {len(lost)} commit(s) exchange lacks; adopting would drop them:\n  " +
                    "\n  ".join(out(team.repo, "log", "-1", "--format=%h %s", c) for c in lost) +
                    f"\nPut them on {ex} first (cherry-pick in the exchange worktree), then check and adopt.")
            if kinds["integration"]:
                die("integration is checked out in " + ", ".join(w["path"] for w in kinds["integration"]) +
                    ": retire that worktree first (migrate retire --only integration)")
            (common / "codeteam-adopt").write_text(ex_tip + "\n")
            try:
                swapped = git(team.repo, "update-ref", f"refs/heads/{team.integration}", ex_tip, old, check=False)
            finally:
                (common / "codeteam-adopt").unlink(missing_ok=True)
            if swapped.returncode:
                die(f"integration moved off its checked tip {old[:10]} during adopt; nothing was adopted: "
                    f"{swapped.stderr.strip()[:400]}")
            record_positions(team, {f"refs/heads/{team.integration}": ex_tip}, "migrate-adopt")
        if not a.force_unchecked and not known:
            with open(team.dir / "green", "a") as f:
                f.write(ex_tip + "\n")
        team.log({"time": now(), "adopt": ex_tip, "from": ex, "checked": not a.force_unchecked,
                  "known_failing": known, "reason": a.reason})
        if known:
            print(f"adopted with known failures (promote waits for a passing Stage 6 run): {' '.join(known)}")
        print(f"integration is now {ex}'s tip {ex_tip[:10]}")
        return
    if a.step == "lanes":
        bad = []
        for lane in lanes:
            if not unpushed(team, ex, prefix + lane):
                continue
            wo = f"v2-{lane.replace('/', '-')}"
            if team.wo_file(wo).exists():
                continue
            zone = lane if lane in team.zones else "orc"
            wo_cut_git(team, zone, wo)
            rec = team.wo(wo)
            rec["migrated"] = "v2 lane"
            team.save_wo(rec)
            r = git(rec["tree"], "merge", "--no-edit", "-q", f"{prefix}{lane}", check=False)
            if r.returncode:
                bad.append(f"{wo}: conflicts in {', '.join(out(rec['tree'], 'diff', '--name-only', '--diff-filter=U').split())}")
        for b in bad:
            print(b)
        sys.exit(REFUSED if bad else 0)
    if a.step == "requests":
        n = done = 0
        for w in kinds["request"]:
            wo = Path(w["path"]).name
            if team.wo_file(wo).exists() or not w.get("branch"):
                continue
            if not unpushed(team, team.integration, w["branch"]) and \
                    not out(w["path"], "status", "--porcelain", "--untracked-files=no"):
                done += 1                    # its work is already on integration: retired, not registered
                continue
            team.save_wo({"wo": wo, "zone": w["zone"], "tree": w["path"], "branch": w["branch"], "cut": now(),
                          "migrated": "v2 request worktree", "base": out(w["path"], "merge-base", "HEAD", team.integration)})
            n += 1
        print(f"registered {n} request worktree(s) as work orders; each pulls from {team.integration} (wo-pull); "
              f"{done} already on {team.integration} (retired at the retire step)")
        return
    if a.step == "reverts":
        bad, n = [], 0
        for sha, zone, orig in exchange_reverts(team, ex):
            wo = reland_name(team, zone, orig)
            if wo is None:
                continue
            wo_cut_git(team, zone if zone in team.zones else "orc", wo, staff_as_orc=True)
            rec = team.wo(wo)
            rec["migrated"] = "v2 reland"
            rec["reland_of"] = orig
            team.save_wo(rec)
            env = dict(os.environ, GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
                       GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
            r = git(rec["tree"], "revert", "--no-edit", sha, check=False, env=env)
            if r.returncode:        # no commit yet: the lead finishes the revert and writes its message
                bad.append(f"{wo}: re-applying {orig[:10]} conflicts; the tree is left mid-revert for its lead")
            else:
                # git's body names the reverted commit id; keep its subject and name the work order instead. No
                # MADE_BY: this is the lead's unfinished work and is still reviewed.
                git(rec["tree"], "commit", "--amend", "-q", "-m",
                    out(rec["tree"], "log", "-1", "--format=%B").splitlines()[0] +
                    f"\n\nThis brings back the work taken off exchange before the v5 move, as {wo}.\n", env=env)
                n += 1
            team.notify(zone_coordinator(team, zone if zone in team.zones else "orc"), "NOTE",
                        f"{wo}: the work taken off exchange before the v5 move ({orig[:10]}) "
                        f"is back in a work order tree, {rec['tree']}, unfinished as it was. Finish it there and land it "
                        f"(codeteam-land land {wo}).")
        print(f"{n} reverted item(s) back as work orders in progress")
        for b in bad:
            print(b)
        sys.exit(REFUSED if bad else 0)
    if a.step == "retire":
        n = archive_stashes(team)
        if n:
            print(f"kept {n} stash(es) as refs/archive/v2/stash/<n>")
        only = set(a.only or ["lane", "exchange", "integration", "done"])
        kinds["done"] = [w for w in kinds["request"] if w.get("branch") and not team.wo_file(Path(w["path"]).name).exists()
                         and not unpushed(team, team.integration, w["branch"])]
        left = []
        for kind in ("lane", "exchange", "integration", "done"):
            if kind not in only:
                continue
            for w in kinds[kind]:
                if out(w["path"], "status", "--porcelain", "--untracked-files=no"):
                    left.append(w["path"])
                    continue
                git(team.repo, "worktree", "remove", "--force", w["path"], check=False)
        for b in [ex, *[prefix + l for l in lanes]]:
            git(team.repo, "update-ref", f"refs/archive/v2/{b}", b, check=False)
        for p in left:
            print(f"kept (uncommitted changes; a human decides): {p}")
        print("retired; branches archived under refs/archive/v2/")
        sys.exit(REFUSED if left else 0)

import json
import re
from pathlib import Path

from dan.landing.checks.proof import prove_commit, result_ids
from dan.landing.documents.names import reland_name
from dan.landing.landing.workspace import Lock
from dan.landing.positions.guard import record_positions
from dan.landing.shared.commands import REFUSED, die, git, now, out
from dan.landing.v2_move.inventory import (
    archive_stashes,
    exchange_reverts,
    unpushed,
    v2_layout,
)
from dan.landing.validation.check import alpha_check
from dan.landing.validation.history import results
from dan.landing.validation.tier import alpha_cfg
from dan.landing.wo_trees.cut import wo_cut_git
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts

# Over 150 lines: cmd_migrate is one function, and cutting it would mean new functions, not a move.


def cmd_migrate(ports: LandingPorts, team, a):
    ex, prefix, kinds, lanes = v2_layout(ports, team)
    common = Path(out(ports, team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    ex_tip = out(ports, team.repo, "rev-parse", ex)
    if a.step == "plan":
        it = out(ports, team.repo, "rev-parse", team.integration)
        green = [] if jin2(team.m) else [r for r in results(ports, team) if r["hash"] == ex_tip]
        ports.emit(
            f"exchange {ex} at {ex_tip[:10]}; integration at {it[:10]}; "
            f"{out(ports, team.repo, 'rev-list', '--count', f'{team.integration}..{ex}')} commits on exchange not on integration; "
            f"{out(ports, team.repo, 'rev-list', '--count', f'{ex}..{team.integration}')} on integration not on exchange"
        )
        ports.emit(f"step 2 (validation tier on exchange's tip): {green[-1]['result'] if green else 'not run'}")
        for c in dict.fromkeys(
            out(ports, team.repo, "rev-list", "--no-merges", f"{ex}..{team.integration}").split()
            + out(ports, team.repo, "rev-list", "--no-merges", f"{ex}..{team.m.get('base', 'main')}").split()
        ):
            ports.emit(
                f"  on integration or base, not on exchange (put it on exchange before adopt): "
                f"{out(ports, team.repo, 'log', '-1', '--format=%h %s', c)}"
            )
        ports.emit("\nlanes with finished, unpushed work (step 4: each becomes a work order tree):")
        n = 0
        for lane in lanes:
            files = unpushed(ports, team, ex, prefix + lane)
            if files:
                n += 1
                ports.emit(f"  {lane}: {len(files)} file(s)")
        ports.emit(f"  ({n} of {len(lanes)} lanes)")
        ports.emit(f"\nrequest worktrees (step 5: registered as work orders in progress): {len(kinds['request'])}")
        dirty = [w for w in kinds["request"] if out(ports, w["path"], "status", "--porcelain", "--untracked-files=no")]
        ports.emit(f"  with uncommitted changes: {len(dirty)}")
        ports.emit(
            f"\nretired at step 6: {len(kinds['lane'])} standing lane worktrees, {len(kinds['exchange'])} exchange, "
            f"{len(kinds['integration'])} integration worktree(s); their branches kept under refs/archive/v2/"
        )
        dl = [
            w
            for w in kinds["lane"] + kinds["exchange"] + kinds["integration"]
            if out(ports, w["path"], "status", "--porcelain", "--untracked-files=no")
        ]
        for w in dl:
            ports.emit(f"  has uncommitted changes (a human decides): {w['path']}")
        rv = exchange_reverts(ports, team, ex)
        ports.emit(f"\nunfinished work reverted off exchange, back as work orders (reverts step): {len(rv)}")
        for sha, zone, orig in rv:
            ports.emit(f"  {zone}: {orig[:10]} (reverted in {sha[:10]})")
        stashes = [l for l in out(ports, team.repo, "stash", "list", "--format=%gd").splitlines() if l]
        ports.emit(f"\nstashes kept as archived branches at retire: {len(stashes)}")
        if kinds["other"]:
            ports.emit(f"\nleft alone ({len(kinds['other'])}): " + ", ".join(w["path"] for w in kinds["other"][:8]))
        return
    if jin2(team.m) and a.step in ("check", "adopt"):
        answer = prove_commit(ports, team, ex_tip)
        if a.step == "check":
            ports.emit(json.dumps({"commit": ex_tip, "result_ids": result_ids(answer)}))
            raise SystemExit(1 if answer["exit"] else 0)
        if answer["exit"]:
            die(ports, f"exchange's tip {ex_tip[:10]} is not proven; it is not adopted")
    if a.step == "check":
        r = alpha_check(ports,
            team, alpha_cfg(ports, team) or die(ports, "no [land.alphallm] in the manifest"), ex_tip
        )
        ports.emit(json.dumps(r))
        raise SystemExit(0 if r["result"] == "pass" else 1)
    if a.step == "adopt":
        if a.force_unchecked and ports.environment().get("CODETEAM_LAND_DRYRUN") != "1":
            die(ports, "--force-unchecked is for the throwaway dry run only (CODETEAM_LAND_DRYRUN=1)")
        known = None
        docs_sfx = tuple(team.c("docs_only_suffixes", [".md"]))

        def docs_since_pass():  # the gate's own rule: a docs-only change runs no build and no tests
            for r in reversed(results(ports, team)):
                if (
                    r["result"] == "pass"
                    and r["hash"] != ex_tip
                    and git(ports, team.repo, "merge-base", "--is-ancestor", r["hash"], ex_tip, check=False).returncode
                    == 0
                ):
                    files = out(ports, team.repo, "diff", "--name-only", r["hash"], ex_tip).split()
                    if files and all(f.endswith(docs_sfx) for f in files):
                        return r["hash"]
            return None

        if not jin2(team.m) and not (
            a.force_unchecked
            or any(r["hash"] == ex_tip and r["result"] == "pass" for r in results(ports, team))
            or docs_since_pass()
        ):
            red = next(
                (r for r in reversed(results(ports, team)) if r["hash"] == ex_tip and r["result"] == "fail"), None
            )
            failing = (
                sorted(set(re.findall(r"FAILED ZONES:([^|]*)", (red or {}).get("tail", ""))[-1].split()))
                if red and "FAILED ZONES:" in red.get("tail", "")
                else []
            )
            log = Path(ports.files.expanduser("~", strict=True)) / "land-check-logs" / f"{ex_tip}.log"
            if (
                red and not failing and ports.files.exists(log)
            ):  # a suite with no zone summary (codegraph's vitest): its test files
                plain = re.sub(r"\x1b\[[0-9;]*m", "", ports.files.read_text(log, errors="replace"))
                failing = sorted(set(re.findall(r"FAIL\s+(?:\w+\s+)?(\S+?\.(?:test|spec)\.[cm]?[jt]sx?)\b", plain)))
            allowed = set(a.known_failing or [])
            if not (red and failing and allowed and set(failing) <= allowed):
                die(
                    ports,
                    f"exchange's tip {ex_tip[:10]} has no passing validation-tier run (migrate check)"
                    + (f"; failing: {' '.join(failing)}" if failing else "")
                    + ("; --known-failing must name every failing zone" if allowed else "")
                    + "; it is not adopted",
                )
            known = failing  # Bob's named exception: adopted red, never marked green
        base_ref = team.m.get("base", "main")
        # The check, the move and its record share one lock so no tool move lands between them and the queue's guard
        # never sees integration moved unrecorded; the swap below refuses a move by anything that ignores the lock.
        with Lock(ports, team):
            old = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
            behind = list(
                dict.fromkeys(
                    out(ports, team.repo, "rev-list", "--no-merges", f"{ex_tip}..{old}").split()
                    + out(ports, team.repo, "rev-list", "--no-merges", f"{ex_tip}..{base_ref}").split()
                )
            )
            ex_tree = out(ports, team.repo, "rev-parse", f"{ex_tip}^{{tree}}")

            def already_on_exchange(c):  # merging it into exchange's checked tip changes nothing
                r = git(ports, team.repo, "merge-tree", "--write-tree", ex_tip, c, check=False)
                return r.returncode == 0 and r.stdout.split()[0] == ex_tree

            lost = [c for c in behind if not already_on_exchange(c)]
            if lost:
                die(
                    ports,
                    f"integration or {base_ref} has {len(lost)} commit(s) exchange lacks; adopting would drop them:\n  "
                    + "\n  ".join(out(ports, team.repo, "log", "-1", "--format=%h %s", c) for c in lost)
                    + f"\nPut them on {ex} first (cherry-pick in the exchange worktree), then check and adopt.",
                )
            if kinds["integration"]:
                die(
                    ports,
                    "integration is checked out in "
                    + ", ".join(w["path"] for w in kinds["integration"])
                    + ": retire that worktree first (migrate retire --only integration)",
                )
            ports.files.write_text(common / "codeteam-adopt", ex_tip + "\n")
            try:
                swapped = git(
                    ports, team.repo, "update-ref", f"refs/heads/{team.integration}", ex_tip, old, check=False
                )
            finally:
                ports.files.remove(common / "codeteam-adopt", missing_ok=True)
            if swapped.returncode:
                die(
                    ports,
                    f"integration moved off its checked tip {old[:10]} during adopt; nothing was adopted: "
                    f"{swapped.stderr.strip()[:400]}",
                )
            record_positions(ports, team, {f"refs/heads/{team.integration}": ex_tip}, "migrate-adopt")
        if not jin2(team.m) and not a.force_unchecked and not known:
            ports.files.append(team.dir / "green", ex_tip + "\n")
        team.log(
            {
                "time": now(ports),
                "adopt": ex_tip,
                "from": ex,
                **({"result_ids": result_ids(answer)} if jin2(team.m) else
                   {"checked": not a.force_unchecked, "known_failing": known}),
                "reason": a.reason,
            }
        )
        if known:
            ports.emit(f"adopted with known failures (promote waits for a passing Stage 6 run): {' '.join(known)}")
        ports.emit(f"integration is now {ex}'s tip {ex_tip[:10]}")
        return
    if a.step == "lanes":
        bad = []
        for lane in lanes:
            if not unpushed(ports, team, ex, prefix + lane):
                continue
            wo = f"v2-{lane.replace('/', '-')}"
            if ports.files.exists(team.wo_file(wo)):
                continue
            zone = lane if lane in team.zones else "orc"
            wo_cut_git(ports, team, zone, wo)
            rec = team.wo(wo)
            rec["migrated"] = "v2 lane"
            team.save_wo(rec)
            r = git(ports, rec["tree"], "merge", "--no-edit", "-q", f"{prefix}{lane}", check=False)
            if r.returncode:
                bad.append(
                    f"{wo}: conflicts in {', '.join(out(ports, rec['tree'], 'diff', '--name-only', '--diff-filter=U').split())}"
                )
        for b in bad:
            ports.emit(b)
        raise SystemExit(REFUSED if bad else 0)
    if a.step == "requests":
        n = done = 0
        for w in kinds["request"]:
            wo = Path(w["path"]).name
            if ports.files.exists(team.wo_file(wo)) or not w.get("branch"):
                continue
            if not unpushed(ports, team, team.integration, w["branch"]) and not out(
                ports, w["path"], "status", "--porcelain", "--untracked-files=no"
            ):
                done += 1  # its work is already on integration: retired, not registered
                continue
            team.save_wo(
                {
                    "wo": wo,
                    "zone": w["zone"],
                    "tree": w["path"],
                    "branch": w["branch"],
                    "cut": now(ports),
                    "migrated": "v2 request worktree",
                    "base": out(ports, w["path"], "merge-base", "HEAD", team.integration),
                }
            )
            n += 1
        ports.emit(
            f"registered {n} request worktree(s) as work orders; each pulls from {team.integration} (wo-pull); "
            f"{done} already on {team.integration} (retired at the retire step)"
        )
        return
    if a.step == "reverts":
        bad, n = [], 0
        for sha, zone, orig in exchange_reverts(ports, team, ex):
            wo = reland_name(ports, team, zone, orig)
            if wo is None:
                continue
            owner = zone if zone in team.zones else "orc"
            wo_cut_git(ports, team, owner, wo, staff_as_orc=True)
            rec = team.wo(wo)
            rec["migrated"] = "v2 reland"
            rec["reland_of"] = orig
            team.save_wo(rec)
            env = dict(
                ports.environment(),
                GIT_AUTHOR_NAME="codeteam-land",
                GIT_COMMITTER_NAME="codeteam-land",
                GIT_AUTHOR_EMAIL="codeteam@local",
                GIT_COMMITTER_EMAIL="codeteam@local",
            )
            r = git(ports, rec["tree"], "revert", "--no-edit", sha, check=False, env=env)
            if r.returncode:  # no commit yet: the lead finishes the revert and writes its message
                bad.append(f"{wo}: re-applying {orig[:10]} conflicts; the tree is left mid-revert for its lead")
            else:
                # git's body names the reverted commit id; keep its subject and name the work order instead. No
                # MADE_BY: this is the lead's unfinished work and is still reviewed.
                git(
                    ports,
                    rec["tree"],
                    "commit",
                    "--amend",
                    "-q",
                    "-m",
                    out(ports, rec["tree"], "log", "-1", "--format=%B").splitlines()[0]
                    + f"\n\nThis brings back the work taken off exchange before the v5 move, as {wo}.\n",
                    env=env,
                )
                n += 1
            team.notify(
                ports.zone_coordinator(team, owner),
                "NOTE",
                f"{wo}: the work taken off exchange before the v5 move ({orig[:10]}) "
                f"is back in a work order tree, {rec['tree']}, unfinished as it was. Finish it there; it lands "
                f"with its zone's squash (codeteam-land squash {owner}).",
            )
        ports.emit(f"{n} reverted item(s) back as work orders in progress")
        for b in bad:
            ports.emit(b)
        raise SystemExit(REFUSED if bad else 0)
    if a.step == "retire":
        n = archive_stashes(ports, team)
        if n:
            ports.emit(f"kept {n} stash(es) as refs/archive/v2/stash/<n>")
        only = set(a.only or ["lane", "exchange", "integration", "done"])
        kinds["done"] = [
            w
            for w in kinds["request"]
            if w.get("branch")
            and not ports.files.exists(team.wo_file(Path(w["path"]).name))
            and not unpushed(ports, team, team.integration, w["branch"])
        ]
        left = []
        for kind in ("lane", "exchange", "integration", "done"):
            if kind not in only:
                continue
            for w in kinds[kind]:
                if out(ports, w["path"], "status", "--porcelain", "--untracked-files=no"):
                    left.append(w["path"])
                    continue
                git(ports, team.repo, "worktree", "remove", "--force", w["path"], check=False)
        for b in [ex, *[prefix + l for l in lanes]]:
            git(ports, team.repo, "update-ref", f"refs/archive/v2/{b}", b, check=False)
        for p in left:
            ports.emit(f"kept (uncommitted changes; a human decides): {p}")
        ports.emit("retired; branches archived under refs/archive/v2/")
        raise SystemExit(REFUSED if left else 0)

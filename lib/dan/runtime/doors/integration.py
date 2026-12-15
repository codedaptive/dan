from __future__ import annotations

from dan.runtime.records import Records
from dan.runtime.roles import Roles
from dan.runtime.say import Say
from dan.runtime.worktrees import Worktrees

import sys
from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.doors.checks import (
    check_feature,
    refuse_if_landing,
    require_clean,
    tier_worktree,
)
from dan.runtime.doors.ready import require_ready
from dan.runtime.doors.squash import (
    merge_into,
    squash_onto,
)
from dan.runtime.git import (
    git,
    out,
)


def cmd_integrate(session: Session, t, args):
    """Squash a settled set of features from exchange into one commit on integration."""
    ports = session.ports
    refuse_if_landing(t, "integrate")
    team = Records.load_team(session, t, write=True)
    iw, ew = tier_worktree(ports, t, "integration"), tier_worktree(ports, t, "exchange")
    require_clean(ports, iw)
    feats = [check_feature(x) for x in args.features]
    recs = team.get("features", {})
    for x in feats:
        if x not in recs:
            sys.exit(f"unknown feature '{x}'")
        if recs[x]["state"] != "lanes":
            sys.exit(f"feature '{x}' is already on {recs[x]['state']}")
    require_ready(session, t, "integrate", feats, out(ports, t.repo, "rev-parse", t.exchange))
    order = out(ports, t.repo, "rev-list", "--reverse", f"{t.integration}..{t.exchange}").split()
    # A feature's commits not yet taken: an earlier --picks integrate may have taken some.
    left = {x: [c for c in recs[x]["exchange"] if c not in set(recs[x].get("integrated", []))] for x in feats}
    wanted = {c for x in feats for c in left[x]}
    if args.picks:
        picks = read_picks(ports, t, args.picks)
        stray = [p for p in picks if p not in wanted or p not in order]
        if stray:
            sys.exit(f"{len(stray)} pick(s) are not commits of {', '.join(feats)} still on {t.exchange} "
                     f"beyond {t.integration}: {' '.join(p[:10] for p in stray[:10])}"
                     f"{' ...' if len(stray) > 10 else ''}")
        empty = [x for x in feats if not set(left[x]) & set(picks)]
        if empty:
            sys.exit(f"no picks for {', '.join(empty)}; leave it out of this set")
        wanted = set(picks)
    commits = [c for c in order if c in wanted]
    if not commits:
        sys.exit("none of these features' commits are on exchange beyond integration")
    taken = {x: [c for c in left[x] if c in wanted] for x in feats}
    held = {x: [c for c in left[x] if c not in wanted] for x in feats}
    partial = [x for x in feats if held[x]]
    old = out(ports, iw, "rev-parse", "HEAD")
    for c in commits:
        r = git(ports, iw, "cherry-pick", "--no-commit", c, check=False)
        if r.returncode:
            files = out(ports, iw, "diff", "--name-only", "--diff-filter=U")
            git(ports, iw, "cherry-pick", "--abort", check=False)
            git(ports, iw, "reset", "-q", "--hard", old)
            sys.exit(f"commit {c[:10]} does not apply on {t.integration}.\n"
                     f"Conflicts: {files or r.stderr.strip()}\n{t.integration} was left as it was.")
    lines = "\n".join(out(ports, t.repo, "log", "-1", "--format=%h %s", c) for c in commits)
    msg = f"{args.message}\n\nFeatures: {', '.join(feats)}\nSquashes:\n{lines}"
    if partial:
        later = "\n".join(out(ports, t.repo, "log", "-1", "--format=%h %s", c) for x in partial for c in held[x])
        msg += f"\nPartly integrated: {', '.join(partial)}\nHeld back for a later set:\n{later}"
    r = git(ports, iw, "commit", "-q", "--allow-empty", "-m", msg, check=False)
    if r.returncode:
        git(ports, iw, "reset", "-q", "--hard", old)
        sys.exit(f"commit on {t.integration} failed:\n{r.stderr.strip()}")
    new = out(ports, iw, "rev-parse", "HEAD")
    team["last_integrate"] = {"before": old, "commit": new, "features": feats, "taken": taken}
    for x in feats:
        if held[x]:
            # Stays on exchange with the rest still to come; its next set takes only those.
            recs[x]["integrated"] = [*recs[x].get("integrated", []), *taken[x]]
        else:
            recs[x]["state"] = t.integration
            recs[x].pop("integrated", None)
    Records.save_json(session, t.team_file, team)
    down = merge_into(session, t, ew, t.integration)
    Worktrees.backup(session, t, t.integration, t.exchange)
    Say.post(session, t, t.general, t.builder or t.orc_name(), "PUSHED", Roles.tier_recipient(t),
         f"{t.integration} {new[:10]} features {', '.join(feats)}: {args.message}"
         + (f" (partly: {', '.join(f'{x}, {len(held[x])} held back' for x in partial)})" if partial else "")
         + ("" if down else f" ({t.exchange} did not take it: conflicts)"))
    print(f"integrated {', '.join(feats)} as {new[:10]} on {t.integration}", file=session.ports.stdout())


def cmd_promote(session: Session, t, args):
    """Squash integration into one commit on base; merge it down the line. Refuse landing-enabled teams."""
    ports = session.ports
    refuse_if_landing(t, "promote",
                      f"Promote with: codeteam-land {t.manifest} promote (Stage 7 now: it takes the newest landing commit "
                      "that passed Stage 6, with every test failure at or before it fixed at or before it)")
    team = Records.load_team(session, t, write=True)
    iw, ew = tier_worktree(ports, t, "integration"), tier_worktree(ports, t, "exchange")
    require_clean(ports, iw)
    recs = team.get("features", {})
    feats = sorted(x for x, r in recs.items() if r["state"] == t.integration)
    if not feats:
        sys.exit(f"no features on {t.integration} waiting for {t.base}")
    tip = out(ports, t.repo, "rev-parse", t.integration)
    require_ready(session, t, "promote", feats, tip)
    # Orc #6695 (fact 0f3df94a): promote keeps short ids; moot's changelog-from-kong.py reads them.
    body = out(ports, t.repo, "log", "--reverse", "--format=%h %s", f"{t.base}..{t.integration}")
    new = squash_onto(ports, t, iw, t.base, f"{args.message}\n\nFeatures: {', '.join(feats)}\nPromotes:\n{body}")
    if new is None:
        sys.exit(f"{t.base} has moved; merge it into {t.integration} first "
                 f"(git merge {t.base} in {iw})")
    for x in feats:
        recs[x]["state"] = t.base
    team["last_integrate"] = {}
    Records.save_json(session, t.team_file, team)
    merge_into(session, t, iw, t.base)
    merge_into(session, t, ew, t.integration)
    Worktrees.backup(session, t, t.integration, t.exchange)
    Say.post(session, t, t.general, t.builder or t.orc_name(), "PUSHED", Roles.base_recipients(session, t),
         f"{t.base} {new[:10]} features {', '.join(feats)}: {args.message}. "
         f"Ready to ship. Lanes run pull-down.")
    for x, a in t.assistants.items():
        # Designers get no automatic message, external or not.
        if not t.managed(x) and a.get("role") != "designer":
            Say.post(session, t, t.assistant_channel(x), t.builder or t.orc_name(), "PUSHED", x,
                 f"{t.base} moved to {new[:10]} (features {', '.join(feats)}); ready to ship")
    print(f"promoted {', '.join(feats)} to {t.base} as {new[:10]}", file=session.ports.stdout())


def cmd_discard(session: Session, t, args):
    """Undo the last integrate: integration goes back to where it was."""
    ports = session.ports
    team = Records.load_team(session, t, write=True)
    iw = tier_worktree(ports, t, "integration")
    last = team.get("last_integrate") or {}
    if not last:
        sys.exit("nothing to discard")
    if out(ports, iw, "rev-parse", "HEAD") != last["commit"]:
        sys.exit(f"{t.integration} has moved since the last integrate; nothing was changed")
    require_clean(ports, iw)
    git(ports, iw, "reset", "-q", "--hard", last["before"])
    for x in last["features"]:
        rec = team["features"][x]
        took = set(last.get("taken", {}).get(x, rec["exchange"]))
        if rec["state"] == t.integration:
            # Completed by this integrate: what earlier sets took stays taken.
            rec["state"] = "lanes"
            earlier = [c for c in rec["exchange"] if c not in took]
            if earlier:
                rec["integrated"] = earlier
        else:
            rec["integrated"] = [c for c in rec.get("integrated", []) if c not in took]
            if not rec["integrated"]:
                rec.pop("integrated", None)
    team["last_integrate"] = {}
    Records.save_json(session, t.team_file, team)
    Worktrees.backup(session, t, t.integration)
    Say.post(session, t, t.general, t.builder or t.orc_name(), "NOTE", Roles.tier_recipient(t),
         f"{t.integration} discarded {last['commit'][:10]} (features {', '.join(last['features'])})")
    print(f"{t.integration} back at {last['before'][:10]}", file=session.ports.stdout())


def read_picks(ports: RuntimePorts, t, path):
    """The commits a --picks file names, one per line (the first word; # starts a
    comment), resolved to full ids."""
    try:
        words = [ln.split("#", 1)[0].split() for ln in ports.files.read_text(Path(path)).splitlines()]
    except OSError as e:
        sys.exit(f"--picks: {e}")
    picks = []
    for w in words:
        if not w:
            continue
        r = git(ports, t.repo, "rev-parse", "--verify", "-q", f"{w[0]}^{{commit}}", check=False)
        if r.returncode:
            sys.exit(f"--picks: {w[0]} is not a commit")
        c = r.stdout.strip()
        if c not in picks:
            picks.append(c)
    if not picks:
        sys.exit(f"--picks: {path} names no commits")
    return picks

from __future__ import annotations

from dan.runtime.records import Records
from dan.runtime.roles import Roles
from dan.runtime.say import Say
from dan.runtime.worktrees import Worktrees

import sys

from dan.ports.session import RuntimePorts, Session
from dan.runtime.doors.checks import (
    FEATURE_RE,
    FEATURE_SUBJECT,
    FEATURE_TRAILER,
    LANE_TRAILER,
    check_feature,
    feature_rec,
)
from dan.runtime.git import out


def cmd_register(session: Session, t, args):
    """Record exchange commits under a feature. With no commits, record every
    commit beyond integration that names its feature (a Feature: line, or
    "(feature NAME)" in the subject) and is not yet recorded."""
    ports = session.ports
    team = Records.load_team(session, t, write=True)
    recs = team.setdefault("features", {})
    have = {c for r in recs.values() for c in r["exchange"]}
    pending = out(ports, t.repo, "rev-list", "--reverse", f"{t.integration}..{t.exchange}").split()
    if args.commits:
        if not args.feature:
            sys.exit("name the feature with -f")
        todo = []
        for c in args.commits:
            full = out(ports, t.repo, "rev-parse", "--verify", f"{c}^{{commit}}")
            if full not in pending:
                sys.exit(f"{c} is not on {t.exchange} beyond {t.integration}")
            todo.append((full, check_feature(args.feature)))
    else:
        todo = []
        for c in pending:
            body = out(ports, t.repo, "log", "-1", "--format=%B", c)
            m = FEATURE_TRAILER.search(body) or FEATURE_SUBJECT.search(body.splitlines()[0] if body else "")
            if m and FEATURE_RE.match(m.group(1)):
                todo.append((c, m.group(1)))
    done = []
    for c, f in todo:
        if c in have:
            continue
        rec = feature_rec(team, f)
        if rec["state"] != "lanes":
            sys.exit(f"feature '{f}' is already on {rec['state']}; give {c[:10]} a new feature name")
        body = out(ports, t.repo, "log", "-1", "--format=%B", c)
        lm = LANE_TRAILER.search(body)
        who = args.lane or (lm.group(1) if lm else out(ports, t.repo, "log", "-1", "--format=%an", c))
        if who not in rec["lanes"]:
            rec["lanes"].append(who)
        rec["exchange"].append(c)
        have.add(c)
        done.append(f"{c[:10]} {f}")
    Records.save_json(session, t.team_file, team)
    if done:
        Worktrees.backup(session, t, t.exchange)
    print("\n".join(f"registered {d}" for d in done) if done else "nothing to register", file=session.ports.stdout())


def cmd_ready(session: Session, t, args):
    ports = session.ports
    team = Records.load_team(session, t)
    if t.lab:
        sys.exit("lab teams have no integrate or promote step")
    who = t.display(args.name) if args.name == "orc" else args.name
    if who not in Roles.deciders(t):
        sys.exit(f"READY comes from {', '.join(Roles.deciders(t))}")
    feats = [check_feature(x) for x in args.features]
    unknown = [x for x in feats if x not in team.get("features", {})]
    if unknown:
        sys.exit(f"unknown features: {', '.join(unknown)}")
    tip = out(ports, t.repo, "rev-parse", step_source(t, args.step))
    print(Say.post(session, t, t.general, who, "READY", Roles.ready_recipients(session, t, who), ready_text(args.step, feats, tip)), end="", file=session.ports.stdout())


# ---- moving up: READY from every decider, for the exact set and source tip
def ready_text(step, features, tip):
    return f"{step} {','.join(sorted(features))} @{tip[:10]}"


def ready_names(ports: RuntimePorts, t, step, features, tip):
    want = ready_text(step, features, tip)
    have = set()
    for line in (ports.files.read_text(t.general).splitlines() if ports.files.exists(t.general) else []):
        parts = [x.strip() for x in line.split("|")]
        if len(parts) >= 4 and parts[2].startswith("READY") and parts[3] == want:
            have.add(parts[1])
    return have


def require_ready(session: Session, t, step, features, tip):
    ports = session.ports
    missing = [d for d in Roles.deciders(t) if d not in ready_names(ports, t, step, features, tip)]
    if missing:
        sys.exit(f"waiting for READY from {', '.join(missing)} for `{ready_text(step, features, tip)}`.\n"
                 f"Each posts: {t.cmd('ready')} <name> {step} {' '.join(sorted(features))}")


def step_source(t, step):
    return {"integrate": t.exchange, "promote": t.integration}[step]

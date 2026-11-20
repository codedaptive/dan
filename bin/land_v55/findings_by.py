"""findings_by: one session's latest verdict on a work order or change, then its findings there (findings --by)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def findings_by(team: Team, a: object) -> None:
    """Print a.by's latest verdict on a.feature, then a.by's findings on it, open and closed, through the --open and
    --zone filters; with --json one object {"verdict", "findings", "sent_back"}.

    The verdict is the one the review record keeps, one per reviewer (SPEC-tatertot-stage4-2026-11-20 §4.1): a v5.4
    work order's reviewers map with its tip, or for Kong under [land] v55 the squash's approval (pass) or else its
    latest sent-back round (findings). Earlier rounds' verdicts are not kept; their findings are: the session's own and
    agreed findings, and for Kong under v55 every sent-back round of the change, oldest first, with its
    commit and time (SPEC-tatertot-stage4-2026-11-20 §4.1, v5.5 records). No work order or change: refused."""
    key, by = a.feature, a.by
    if not key:
        host.die(f"findings --by {by} needs the work order or change: findings <wo|change> --by <session>")
    held = None
    verdict = _review_verdict(team, key, by)
    if team.v55 and by == team.c("kong", team.m.get("guard", "Kong")):
        change_id = _squash_change(team, key)
        rounds = [r for r in host.sent_back_records(team) if r["change_id"] == change_id]
        verdict = verdict or _squash_verdict(team, change_id, by, rounds)
        held = [{"change_id": r["change_id"], "commit_id": r["commit_id"], "zone": r["zone"], "where": f["where"],
                 "severity": f["severity"], "what": f["what"], "time": r.get("time")}
                for r in rounds for f in r["findings"]]
    items = host.filtered_findings(_own_findings(team, key, by), a)
    if a.json:
        print(host.json.dumps({"verdict": verdict, "findings": items, "sent_back": held or []}, indent=1))
        return
    print(f"verdict by {by}: {verdict['verdict']} at {verdict['tip'][:12]}" if verdict
          else f"verdict by {by}: none recorded")
    for x in items:
        print(host.finding_line(x))
    # Each send-back round carries its commit and time: before publish, the send-back record keeps Kong's sent-back
    # findings.
    for h in held or []:
        print(f"sent-back {h['change_id']} at {h['commit_id'][:12]}  {h['time'] or 'time not recorded'}  "
              f"sev {h['severity']}  zone {h['zone']}  {h['where']}: {h['what'][:100]}")
    if not items and not held:
        print("no findings")


def _review_verdict(team: Team, key: str, by: str) -> dict | None:
    """by's entry in the v5.4 review record of key, with the record's tip; None without one."""
    try:
        row = host.json.loads((team.dir / "reviews" / f"{host.safe(key)}.json").read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(row, dict) or by not in row.get("reviewers", {}):
        return None
    return {"by": by, "verdict": row["reviewers"][by], "tip": row["tip"]}


def _squash_change(team: Team, key: str) -> str | None:
    """The one change ID starting with key among the approval records and the sent-back rounds; dies on two."""
    ids = sorted({p.stem for p in (team.dir / "approvals").glob("*.json")}
                 | {r["change_id"] for r in host.sent_back_records(team)})
    matches = [i for i in ids if i.startswith(key)]
    if len(matches) > 1:
        host.die(f"{key}: ambiguous, it starts the changes {', '.join(matches)}; give more of the change ID")
    return matches[0] if matches else None


def _squash_verdict(team: Team, change_id: str | None, by: str, rounds: list[dict]) -> dict | None:
    """pass at the approved commit when the change is approved, else findings at its latest sent-back round."""
    if change_id is None:
        return None
    approval = host.approval_record(team, change_id)
    if approval is not None:
        return {"by": by, "verdict": "pass", "tip": approval["commit_id"]}
    return {"by": by, "verdict": "findings", "tip": rounds[-1]["commit_id"]} if rounds else None


def _own_findings(team: Team, key: str, by: str) -> list[dict]:
    """by's findings, own or agreed (also), in key's findings file and every finding naming key in its wos; each
    once."""
    stored = host.load_findings(team, host.findings_key(team, key))
    mine = [f for f in stored if f.get("by") == by or by in f.get("also", [])]
    named = [f for f in host.all_findings(team) if host.reviewer_finding(f, key, [by])]
    return list({f["id"]: f for f in [*mine, *named]}.values())

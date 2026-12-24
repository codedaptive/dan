"""Verdicts for landing reviews."""
import json
from collections.abc import Iterable
from pathlib import Path

from dan.landing.queue.entries import entry_path
from dan.landing.shared.commands import now
from dan.landing.shared.records import save_record
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts
from dan.review.findings import finding_holds

from .findings import all_findings, update_finding
from .records import guard_name, review_path, review_records


def reviewer_finding(finding: dict, wo: str, reviewers: Iterable[str]) -> bool:
    return wo in finding.get("wos", []) and any(
        finding.get("by") == reviewer or reviewer in finding.get("also", []) for reviewer in reviewers)


def verdict_findings(team, wo: str, reviewer: str, since: str, *, ports: LandingPorts) -> list[dict]:
    """The findings the reviewer filed on wo since the review was requested that send it back: not dropped, and not
    a security finding, which holds nothing (rule 12, D552)."""
    return [f for f in all_findings(team, ports=ports) if reviewer_finding(f, wo, [reviewer]) and finding_holds(f)
            and f["state"] != "dropped" and f["time"] >= since]


def accept_stage3(team, row: dict, *, ports: LandingPorts) -> None:
    row["state"] = "land"
    for finding in list(all_findings(team, ports=ports)):
        if finding["state"] == "open" and "test" not in finding and finding_holds(finding) \
                and reviewer_finding(finding, row["wo"], row["seen"]):
            update_finding(team, finding["id"], state="closed", reason="fixed before landing", closed=now(ports), ports=ports)


def send_review_back(team, row: dict, findings: list[dict], reviewer: str, via: str | None = None, *, ports: LandingPorts) -> None:
    p = entry_path(team, row["wo"], ports=ports)
    wos = json.loads(ports.files.read_text(p))["wos"] if p else [row["wo"]]
    if p:
        ports.files.remove(p)
    for wo in wos:
        rec = team.wo(wo)
        rec.pop("queued", None)
        team.save_wo(rec)
    to = seat_recipient(team.m, row["zone"])
    text = "; ".join(f"{f['id']} {f['where']}: {f['what']}" for f in findings)
    team.notify(to, "REQUEST", f"{row['wo']}: Stage 3 findings by {reviewer}: {text}. "
                + (f"Its --with set went back at the verdict on {via}. " if via else "")
                + "Nothing landed. Fix it in the same tree and run land again.")
    team.log({"time": now(ports), "wos": wos, "result": "review findings",
              "reason": f"Stage 3 findings by {reviewer}", "findings": [f["id"] for f in findings]})


def partner_review_back(team, wo: str, findings: list[dict], reviewer: str, via: str, *, ports: LandingPorts) -> None:
    """A set member's findings, filed while the reviewer judged `via`: the member's own record says findings, so its
    next land needs a fix (reviewer_ranges), and the set leaves the queue as for findings on `via` itself."""
    path = review_path(team, wo)
    other = json.loads(ports.files.read_text(path))
    other["reviewers"][reviewer] = "findings"
    other.update(state="findings", sent_back=now(ports))
    seen = other.setdefault("seen", {}).setdefault(reviewer, [])
    if other["tip"] not in seen:
        seen.append(other["tip"])
    save_record(ports, path, other)
    send_review_back(team, other, findings, reviewer, via=via, ports=ports)


def release_reviewed_entry(team, wo: str, *, ports: LandingPorts) -> None:
    p = entry_path(team, wo, ports=ports)
    if p is None:
        return
    entry = json.loads(ports.files.read_text(p))
    records = review_records(team, ports=ports)
    if all(records.get(member, {}).get("state") == "land" for member in entry["wos"]):
        entry["review"] = "land"
        ports.files.write_text(p, json.dumps(entry, indent=1) + "\n")


def finish_set_verdict(team, row: dict, partners: dict[str, list[dict]], reviewer: str, *, ports: LandingPorts) -> None:
    """After the verdict on row: each set member with findings filed in this review goes back with them, and a work
    order cleared to land with no member sent back releases its queue entry."""
    for wo, found in partners.items():
        partner_review_back(team, wo, found, reviewer, row["wo"], ports=ports)
    if row["state"] == "land" and not partners:
        release_reviewed_entry(team, row["wo"], ports=ports)


def stage3_verdict(team, path: Path, row: dict, reviewer: str, *, ports: LandingPorts) -> None:
    findings = verdict_findings(team, row["wo"], reviewer, row["requested"], ports=ports)
    # Findings this reviewer filed on another member of the set during this review (finding_work_orders, D390).
    partners = {o["wo"]: found for o in row.get("with", [])
                if (found := verdict_findings(team, o["wo"], reviewer, row["requested"], ports=ports))}
    row["seen"].setdefault(reviewer, []).append(row["tip"])
    row["reviewers"][reviewer] = "findings" if findings else "pass"
    if findings:
        row.update(state="findings", sent_back=now(ports))
        save_record(ports, path, row)
        send_review_back(team, row, findings, reviewer, ports=ports)
    elif all(value == "pass" for value in row["reviewers"].values()):
        accept_stage3(team, row, ports=ports)
    save_record(ports, path, row)
    finish_set_verdict(team, row, partners, reviewer, ports=ports)
    print(f"{row['wo']}: {row['reviewers'][reviewer]} by {reviewer}; {review_entry_notice(team, row['wo'], ports=ports)}"
          + (f"; the set went back with findings on {', '.join(partners)}" if partners else ""))


def guard_ledger(team, *, ports: LandingPorts) -> str | None:
    guard = guard_name(team)
    return team.c("guard_ledger", None) or next(
        (str(d) for d in (team.root / "exchange" / guard / "ledger", team.root / "design" / guard / "ledger") if ports.files.exists(d)), None)


def ledger_entry(ports: LandingPorts, ledger: str | None, wo: str) -> Path | None:
    if not ledger:
        return None
    path = Path(ports.files.expanduser(ledger), "changelog", f"{wo}.md")
    return path if ports.files.exists(path) else None


def review_entry_notice(team, wo: str, *, ports: LandingPorts) -> str:
    if team.lab:
        return "a lab has no promotion, so no document stamp uses a changelog line: write none (D468)"
    ledger = guard_ledger(team, ports=ports)
    if not ledger:
        return "no guard ledger found"
    if ledger_entry(ports, ledger, wo):
        # The line is published with the documents, so the team's after step judges it (moot #3980: a line naming
        # `docs/_public` failed `make public-docs` and held every stamp).
        after = (team.cfg.get("docs") or {}).get("after")
        return ("your changelog line is the entry when a promotion stamps its documents"
                + (f"; it is published with them and must pass `{after}`" if after else ""))
    return (f"no changelog/{wo}.md in {ledger}: a promotion that stamps its documents uses "
            "the work order's first commit subject")

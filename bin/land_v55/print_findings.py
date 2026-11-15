from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def print_findings(items: list[dict], held: list[dict] | None) -> None:
    """One line per finding, then one per sent-back finding; "no findings" when there are neither."""
    for x in items:
        print(host.finding_line(x))
    for h in held or []:
        print(f"sent-back {h['change_id']} at {h['commit_id'][:12]}  sev {h['severity']}  zone {h['zone']}  "
              f"{h['where']}: {h['what'][:100]}")
    if not items and not held:
        print("no findings")

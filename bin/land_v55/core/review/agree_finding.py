# agree_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def agree_finding(team: Team, feature: str, fid: str, me: str) -> None:
    with FindingsLock(team):
        items = load_findings(team, feature)
        x = next((x for x in items if x["id"] == fid), None) or die(f"no finding {fid} in {feature}")
        if me != x["by"] and me not in x["also"]:
            x["also"].append(me)
        save_findings(team, feature, items)
    print(f"{fid}: {me} agrees (no new request)")

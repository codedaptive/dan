# send_review_back: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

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
    team.log({"time": now(), "wos": wos, "result": "review findings",
              "reason": f"Stage 3 findings by {reviewer}", "findings": [f["id"] for f in findings]})

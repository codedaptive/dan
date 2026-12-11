# collect_stamps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def collect_stamps(team: Team, h: str, base: str, pend: list[dict]) -> list[dict]:
    is_anc = ancestry(team)
    take = [row for row in pend if is_anc(row["hash"], h)]
    seen = {row["wo"] for row in pend}
    stamped = team.dir / "docs-stamped.jsonl"
    if stamped.exists():
        seen.update(json.loads(line)["wo"] for line in stamped.read_text().splitlines() if line.strip())
    for row in read_landing_rows(team):
        if not stamp_owed(row, seen, base, h, is_anc):
            continue
        rec = landed_rec(team, row["wos"][0]) or {}
        if rec.get("made_by") == "codeteam-land":
            continue
        if late := stated_stamp(team, row, rec):
            take.append(late)
    return take

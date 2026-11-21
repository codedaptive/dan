# settle_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def settle_stamp(team: Team, pend: list[dict], take: list[dict], tip: str | None) -> None:
    (team.dir / "docs-pending.jsonl").write_text("".join(json.dumps(row) + "\n" for row in pend if row not in take))
    with (team.dir / "docs-stamped.jsonl").open("a") as file:
        for row in take:
            file.write(json.dumps({"wo": row["wo"], "hash": row["hash"], "stamp": tip, "time": now()}) + "\n")

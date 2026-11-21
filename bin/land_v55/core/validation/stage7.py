# stage7: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def stage7(team: Team, C: str) -> str:
    """Persist promotion intent before moving refs; replay all effects before deleting that intent."""
    with Lock(team):
        path = team.dir / "promote.json"
        if path.exists():
            record = json.loads(path.read_text())
            try:
                finish_promotion(team, record)
            except PromotionRefused as ex:
                raise leftover_promotion(path, record, refusal=ex) from ex
        else:
            check_promotion(team, C)
            old_integration = out(team.repo, "rev-parse", team.integration)
            current_base = out(team.repo, "rev-parse", team.m.get("base", "main"))
            if current_base == old_integration and (C == current_base or ancestry(team)(C, current_base)):
                return current_base
            record = {"C": C, "old_integration": old_integration, "time": now()}
            save_record(path, record)
            finish_promotion(team, record)
        path.unlink()
        return record["C"]

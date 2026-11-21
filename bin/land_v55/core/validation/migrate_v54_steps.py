# migrate_v54_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def migrate_v54_steps(team: Team, path: Path, record: dict) -> None:
    old, base = record["old_integration"], record["base"]
    env = dict(os.environ, **{LAND_TOOL_ENV: "1"})
    landing = git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}", check=False)
    if landing.returncode:
        git(team.repo, "update-ref", f"refs/heads/{team.landing}", old, "", env=env)
    elif landing.stdout.strip() != old:
        die(f"{team.landing} moved from the recorded move-over hash {old}")
    move_done(path, record, "landing")
    cmd_install_hook(team, argparse_ns())
    move_done(path, record, "hook")
    if out(team.repo, "rev-parse", team.integration) != base:
        adopt = Path(out(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "codeteam-adopt"
        adopt.write_text(base + "\n")
        try:
            git(team.repo, "update-ref", f"refs/heads/{team.integration}", base, old, env=env)
        finally:
            adopt.unlink(missing_ok=True)
        record_positions(team, {f"refs/heads/{team.integration}": base}, "migrate-v54")
    move_done(path, record, "integration")
    if not any(row.get("move") for row in read_recheck(team)):
        with (team.dir / "recheck.jsonl").open("a") as file:
            file.write(json.dumps(recheck_row(old, "v54-move", [], team.zones, now()) | {"move": True}) + "\n")
    move_done(path, record, "recheck")
    move_backlog(team, base, old)
    move_done(path, record, "backlog")


def move_done(path: Path, record: dict, step: str) -> None:
    if step not in record["done"]:
        record["done"].append(step)
        save_record(path, record)

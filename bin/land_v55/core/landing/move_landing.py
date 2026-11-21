# move_landing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def move_landing(team: Team, tip: str, old: str) -> bool:
    """Compare-and-move landing; a lab's checked-out base uses a fast-forward merge. Under [land] v55 a move that
    succeeds is recorded when landing is a guarded ref (a lab team, where it is base)."""
    env = dict(os.environ, **{LAND_TOOL_ENV: "1"})
    if team.lab and any(Path(h).resolve() == team.repo for h in integration_holders(team)):
        result = git(team.repo, "merge", "--ff-only", "-q", tip, check=False, env=env)
    else:
        result = git(team.repo, "update-ref", f"refs/heads/{team.landing}", tip, old, check=False, env=env)
    if result.returncode:
        print(f"{team.landing} did not move: {result.stderr.strip()}; the entry stays queued", file=sys.stderr)
        return False
    record_positions(team, {f"refs/heads/{team.landing}": tip}, "land")
    return True

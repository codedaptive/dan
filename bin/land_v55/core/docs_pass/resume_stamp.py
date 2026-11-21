# resume_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def resume_stamp(team: Team, wo: str) -> bool:
    if team.wo_file(wo).with_suffix(".landed.json").exists():
        return True
    if not team.wo_file(wo).exists():
        return False
    if entry_path(team, wo):
        return True
    rec = team.wo(wo)
    messages = out(team.repo, "log", "--format=%B", rec["branch"], "--not", team.integration)
    if MADE_BY in messages.splitlines():
        spawn(shlex.join([sys.executable, str(Path(__file__).resolve()), str(team.manifest), "land", wo]))
        return True
    cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="stamp cut without a stamp commit"))
    return False

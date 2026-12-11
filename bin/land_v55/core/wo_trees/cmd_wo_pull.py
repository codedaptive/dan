# cmd_wo_pull: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_wo_pull(team, a):
    sys.exit(wo_pull(team, team.wo(a.wo), landing=a.landing))

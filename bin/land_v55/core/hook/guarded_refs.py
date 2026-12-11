# guarded_refs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def guarded_refs(team):
    refs = [f"refs/heads/{team.landing}", f"refs/heads/{team.integration}"]
    if team.c("guard_base", True):
        refs.append(f"refs/heads/{team.m.get('base', 'main')}")
    return list(dict.fromkeys(refs))

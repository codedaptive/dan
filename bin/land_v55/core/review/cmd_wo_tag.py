# cmd_wo_tag: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_wo_tag(team, a):
    rec = team.wo(a.wo)
    tag_wo(team, rec, a.feature, a.fixes)
    team.save_wo(rec)
    fixed = [*rec.get("fixes", []), *rec.get("slow_fixes", [])]
    print(f"{a.wo}: feature {feature_of(rec)}" + (f"; fixes {', '.join(fixed)}" if fixed else ""))

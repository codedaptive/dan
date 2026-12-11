# cmd_feature_done: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_feature_done(team, a):
    with Lock(team):
        fr = load_feature(team, a.feature)
        fr["done"] = True
        fr["tagged"] = True
        save_feature(team, fr)
    left = open_tagged(team, a.feature)
    started = [] if left else features_due_locked(team, force=a.feature)
    print(f"feature {a.feature}: done" + (f"; review starts when {', '.join(left)} land" if left else
                                         "; review started" if started else "; nothing landed to review"))

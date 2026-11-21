# cmd_land_one: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_land_one(team, a):
    if v54_unmoved(team):
        die(NOT_MOVED)
    if team.wo_file(a.wo).exists():
        refuse_request_folder(team.wo(a.wo), "land-one lands git work order trees only")
    # land_one takes Lock itself, so the v55 guard's look at the positions takes it first and releases it.
    with Lock(team):
        if positions_hold(team):
            die("the v55 guard holds the queue: integration or base is off its recorded position")
    sys.exit(land_one(team, a.wo, SimpleNamespace(**globals())))

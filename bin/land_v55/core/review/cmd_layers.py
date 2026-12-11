# cmd_layers: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_layers(team, a):
    """The layer violations at a ref (default landing; integration under [land] v55, where land-change lands on
    integration and there is no landing branch); with --feature, those its latest round added; with --change
    ([land] v55), those the published change added, with the dependency manifests read at its commit and its parent
    only (it wins over --ref and --feature), the text naming the change and --json's ref its commit. Under --change
    each side's order comes from the team manifest at its own commit, or from the disk copy for both sides when the
    manifest is outside the repo; a side whose manifest is in the repo but absent at its commit has no order and no
    violations, so a parent without it makes every violation at the commit new. No order prints a text line, even
    with --json."""
    commit = None
    if a.change:
        order, commit, ref, found = change_layer_changes(team, a.change)
        if not order:
            print(f"no [layers] order in {team.manifest} at {commit}: nothing to check")
            return
    else:
        ref = a.ref or (team.integration if team.v55 else team.landing)
        order, found = layer_violations(team, ref)
        if a.feature:
            ref, found = feature_layer_changes(team, a.feature, ref, found)
    if not order:
        print(f"no [layers] order in {team.manifest}: nothing to check")
        return
    if a.json:
        print(json.dumps({"ref": out(team.repo, "rev-parse", commit or ref), "order": order, "violations": found}, indent=1))
    else:
        for v in found:
            print(f"LAYER {v['from']} ({v['from_layer']}) depends on {v['to']} ({v['to_layer']}): {v['manifest']}")
        print(f"layers: {len(found)} violation{'s' if len(found) != 1 else ''} at {ref} (order: {' < '.join(order)})")
    sys.exit(1 if found else 0)

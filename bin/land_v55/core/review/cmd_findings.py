# cmd_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_findings(team, a):
    """The findings of one feature or published change, or all of them, with --open and --zone filters; under
    [land] v55 the listing of all of them also holds the findings Kong sent back, has not approved since
    and has not dropped (sent-back-drop)."""
    key = findings_key(team, a.feature)
    items = filtered_findings(load_findings(team, key) if key else list(all_findings(team)), a)
    # A named feature or change has no sent-back findings of its own.
    held = ([] if key else sent_back_open(team, a.zone)) if team.v55 else None
    if a.json:
        print(json.dumps(items if held is None else {"findings": items, "sent_back": held}, indent=1))
        return
    print_findings(items, held)

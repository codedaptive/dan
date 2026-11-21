# notify_owners: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def notify_owners(team, started):
    m = team.manifest

    def text(sel):
        lines = []
        for fr, rnd, todo in sel:
            wos = "; ".join(f"{x['wo']} (zone {x['zone']}, {str(x['hash'] or '')[:10]}, "
                            f"passed integration check)" for x in todo)
            lines.append(f"feature {fr['feature']} round {rnd['n']}: {wos}; findings file {findings_path(team, fr['feature'])}")
        return (f"Review after landing ({len(sel)} feature{'s' if len(sel) > 1 else ''}): " + " | ".join(lines) +
                f". Diff of one work order: git -C {team.repo} log --no-merges -p <base>..refs/landed/<wo>. "
                "Read the findings file first; to agree with an "
                f"entry: codeteam-land {m} finding <feature> --same-as <id>. New finding: codeteam-land {m} finding <feature> "
                f"--wo <wo> [--wo <wo2>] --zone <zone> --where <file:line> --severity 1|2|3 --kind <kind> --what <text> "
                f"[--belongs <where it belongs>]. When done with a feature: codeteam-land {m} reviewed <feature>.")

    for o in owners(team):
        extra = ""
        if o == "Nagatha":
            extra = (f" Layer check: codeteam-land {m} layers --feature <feature>. Validation results by commit: "
                     f"{team.dir / 'validation-results.jsonl'}.")
        team.notify(o, "REQUEST", text(started) + extra)

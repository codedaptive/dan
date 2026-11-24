# raise_security_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def raise_security_findings(team, rec, findings, states=None):
    """Raise each of `findings` (security_findings of request rec's folder, which is gone) to the orchestrator with
    one NOTE: its severity, file:line, owner (its own, or the zone), work order (its own, or rec's) and text (rule 12:
    the raise waits for nothing). `states` are hold_security_findings' sentences, one per finding, for a joined
    folder; with none, each NOTE says the folder was removed without a join, so no publish files the finding."""
    zone = rec["zone"]
    unheld = f"Held nothing: {rec['tree']} was removed without a join, so no publish files it; it is raised only."
    for finding, state in zip(findings, states or [unheld] * len(findings)):
        team.notify(team.c("orchestrator", "orc"), "NOTE",
                    f"SECURITY | zone {zone} | work order {finding.get('wo') or rec['wo']} | "
                    f"sev {finding.get('severity')} | {finding.get('where')}: {finding.get('text')} | "
                    f"owner {finding.get('owner') or zone}. {state} It holds no work (rule 12).")

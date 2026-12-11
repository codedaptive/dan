from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def v54_orc_refusal(team: Team, wos: list[str]) -> str | None:
    """Under [land] v55 the git landing of an orc work order a person cut is refused: the refusal for the first such
    work order in wos, else None. The tool's own cuts (made_by codeteam-land: docs stamps, reverts) and the
    migration's (migrated) stay on the git landing."""
    if getattr(team, "v55", None) is not True:    # a Team always sets v55; a test's stand-in team may not
        return None
    for wo in wos:
        if not team.wo_file(wo).exists():
            continue
        rec = team.wo(wo)
        if ("workspace" not in rec and rec.get("zone") == "orc" and rec.get("made_by") != "codeteam-land"
                and "migrated" not in rec):
            integrator = host.integration_builder(team)
            name = "the integrator" if integrator is None else f"the integrator ({integrator})"
            return (f"{wo}: under [land] v55 orc's work lands as zone orc, not by the git landing: wo-cut orc <name> "
                    "--goal \"<goal>\" --done \"<done>\", "
                    "ccwuji save, join <name>, zit orc, squash orc, approve <change> <commit>; then "
                    f"{name} runs land-change <change> and land-verdict <change> pass|fail (SPEC v5.5 §2)")
    return None

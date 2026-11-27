"""bin/codeteam's module-level values of its roles section (settings, texts, caches), in its source order, kept in one
file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('PROCESS_RULE', 'PROCESS_RULE_NO_OWNER', 'PROCESS_RULE_CODETEAM', 'LAND_ORC_BULLETS', 'LAND_ORC_BULLETS_V55',
           'LAND_ORC_FINDINGS_V55', 'LAB_LAND_ORC_BULLETS')

_PROCESS_RULE_OPENING = (
    "## Your work, and what is not yours\n\n"
    "Your work is this team's product. How work is built, tested, gated, committed, pushed and landed is process, and "
    "process is team codeteam's: the harness (codeteam, the agent catalog, role and agent files, `.claude` settings, "
    "rules and hooks, herdr) and also any process machinery inside your repo (git hooks, gate and push-check scripts, "
    "test-runner wrappers, Makefile guard targets). Never build or change process yourself, and never write a ruling "
    "that adds a mechanical check. ")
PROCESS_RULE = _PROCESS_RULE_OPENING + (
    "When something in the process is slow, wrong or missing, {orc} sends one REQUEST with the problem and the "
    "evidence to the one who owns it:\n"
    "- A change to a stage, a gate, a lane cut or a check rule (what is checked, how strictly), with what it costs, "
    "goes to team codeteam: `{say} {orc} REQUEST {owner} \"<text>\"`. Team codeteam brings it to Bob, who decides.\n"
    "- A team's setup (manifest values such as root_files, env such as ZONE_CHECK_CMD, the queue dir; installs; "
    "hooks paths; services) goes to creator: `{say} {orc} REQUEST creator \"<text>\"`. Creator fixes it with no "
    "wait on Bob.\n"
    "- A bug in the tools (the harness's code doing the wrong thing) goes to {owner}: "
    "`{say} {orc} REQUEST {owner} \"<text>\"`. {owner} fixes it.\n"
    "Lanes tell {orc}; then carry on with the product.")
# No team in TOOL_DIR/teams has TOOL_DIR as its repo, so there is no orchestrator name or manifest and no say line:
# routes 1 and 3 name team codeteam's orchestrator generically, route 2 names creator.
PROCESS_RULE_NO_OWNER = _PROCESS_RULE_OPENING + (
    "When something in the process is slow, wrong or missing, {orc} sends one REQUEST with the problem and the "
    "evidence to the one who owns it:\n"
    "- A change to a stage, a gate, a lane cut or a check rule (what is checked, how strictly), with what it costs, "
    "goes to team codeteam's orchestrator, which brings it to Bob for a decision.\n"
    "- A team's setup (manifest values such as root_files, env such as ZONE_CHECK_CMD, the queue dir; installs; "
    "hooks paths; services) goes to creator, who fixes it with no wait on Bob.\n"
    "- A bug in the tools (the harness's code doing the wrong thing) goes to team codeteam's orchestrator, which "
    "fixes it.\n"
    "Lanes tell {orc}; then carry on with the product.")
PROCESS_RULE_CODETEAM = (
    "## Requests from other teams\n\n"
    "Other teams' orchestrators send you process requests. Each goes where it belongs:\n"
    "- A change to a stage, a gate, a lane cut or a check rule (what is checked, how strictly) goes to Bob for a "
    "decision before any work: put it to him with the problem, the evidence, the cost and your recommendation. "
    "Never implement one he has not approved.\n"
    "- A team's setup (manifest values such as root_files, env such as ZONE_CHECK_CMD, the queue dir; installs; "
    "hooks paths; services) is creator's: it goes to creator as one REQUEST with the evidence, and creator fixes it "
    "with no wait on Bob.\n"
    "- A bug in the tools (the harness's code doing the wrong thing) is yours: fix it.\n"
    "Never let a team build process in its own repo.")
LAND_ORC_BULLETS = (
    "- Work lands one work order at a time through `{land} queue-run` (v5.4): before it lands, the tool checks it "
    "(Stage 2: at `{land} land`, in its own tree, the whole-repo type check, the unit tests and the repo's "
    "gates; at `{land} queue-run`, the integration tests of every zone the change reaches, run once per batch on "
    "integration's tip with the queue's other ready work orders; on a failure, those "
    "whose diff holds code on the failing test's path go back and the rest land, or with none matching all "
    "land and the failure is a fix finding for its zone) and Kong reviews the work order's own commits (Stage 3; "
    "a work order the tool makes "
    "itself skips review, by the tool's record). "
    "A security finding holds no landing, approval or promotion: it is recorded with its severity, file:line and "
    "owning zone, comes to you, and is fixed forward by a work order in that zone. The step that makes code public "
    "is the only security gate (rule 12): where a team has a Backporter, a session outside this repo that a "
    "promote's PUSHED tells to ship, it is that Backporter; a public release of a fork or tool would be another. "
    "No such gate is built in this repo, and on a team with no Backporter, or in a flow with no promote, nothing "
    "here hands code to one. A security finding holds nothing on the private branches. Other findings go "
    "back to the zone's coordinator and nothing lands; reviewed "
    "work orders are merged onto the landing branch (Stage 4). You do not sequence or hold landings unless you "
    "choose to (`land-next`, `land-hold <wo> --because '<reason>'`, `land-hold <wo> --release`).\n"
    "- A zone that needs another zone's change asks you; you send it to the owning zone as a work order. When "
    "Stage 7 promotes it, the waiting zone is told and pulls it. No zone ever takes another's unfinished work.")

# SPEC v5.5 §2, §7-§8: each zone's squash goes up through Kong and Nagatha; the spec has no step that queues or
# holds landings.
LAND_ORC_BULLETS_V55 = (
    "- Work lands one zone squash at a time (v5.5). Each zone joins its requests, runs its zone integration tests "
    "(`{land} zit <zone>`) and makes one squash (`{land} squash <zone>`), which goes to Kong. Kong approves it (G5); "
    "a security finding never holds that approval or a landing: Kong raises it to you at once with its severity, "
    "file:line and owning zone and records it once the squash is published, and it becomes a FIX-FORWARD request "
    "in that zone. The step that makes code public is the only security gate (rule 12): where a team has a "
    "Backporter, a session outside this repo that a promote's PUSHED tells to ship, it is that Backporter; a "
    "public release of a fork or tool would be another. No such gate is built in this repo, and on a team with "
    "no Backporter, or in a flow with no promote, nothing here hands code to one. A security finding holds "
    "nothing on the private branches. "
    "{findings} Nagatha lands approved squashes on integration "
    "with the landing script and publishes them to the base (G6-G8). You do not sequence or hold landings.\n"
    "- A zone that needs another zone's change asks you; you send it to the owning zone as a work order. It reaches "
    "the waiting zone when that squash is published and the zones are moved onto the new base. No zone ever takes "
    "another's unfinished work.")

# LAND_ORC_BULLETS_V55's {findings}, by the manifest's `review` (review_mode).
LAND_ORC_FINDINGS_V55 = {
    "send-back": "Other findings go back to the zone's coordinator and nothing lands.",
    "fix-forward": ("Kong sends no other finding back either: he approves the squash, and after the publish files "
                    "each code finding as a FIX-FORWARD request in its zone; only a merge conflict or failing landing "
                    "tests stop a squash."),
}

# A landing lab's orchestrator bullets: work lands on the base itself and nothing is promoted or announced (D466).
LAB_LAND_ORC_BULLETS = (
    "- Work lands one work order at a time through `{land} queue-run` (v5.4): before it lands, the tool checks it "
    "(Stage 2: at `{land} land`, in its own tree, the whole-repo type check, the unit tests and the repo's "
    "gates; at `{land} queue-run`, the integration tests of every zone the change reaches, run once per batch on "
    "`{base}`'s tip with the queue's other ready work orders; on a failure, those "
    "whose diff holds code on the failing test's path go back and the rest land, or with none matching all "
    "land and the failure is a fix finding for its zone) and Kong reviews the work order's own commits (Stage 3; "
    "a work order the tool makes "
    "itself skips review, by the tool's record). "
    "A security finding holds no landing or approval: it is recorded with its severity, file:line and owning "
    "zone, comes to you, and is fixed forward by a work order in that zone. The step that makes code public is "
    "the only security gate (rule 12): where a team has a Backporter, a session outside this repo that is told "
    "to ship, it is that Backporter; a public release of a fork or tool would be another. No such gate is built "
    "in this repo, and on a team with no Backporter, nothing here hands code to one. A security finding holds "
    "nothing on the private branches. "
    "Other findings go back "
    "to the zone's coordinator and nothing lands; reviewed "
    "work orders are merged onto `{base}` (Stage 4). You do not sequence or hold landings unless you "
    "choose to (`land-next`, `land-hold <wo> --because '<reason>'`, `land-hold <wo> --release`).\n"
    "- A zone that needs another zone's change asks you; you send it to the owning zone as a work order. Once it "
    "lands (Stage 4) it is on `{base}`, and the waiting zone takes it with `{land} wo-pull <wo>`; the landing tool "
    "sends no notice. No zone ever takes another's unfinished work.")

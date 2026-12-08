"""bin/codeteam's module-level values of its roles section (settings, texts, caches), in its source order, kept in one
file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('PROCESS_RULE', 'PROCESS_RULE_NO_OWNER', 'PROCESS_RULE_CODETEAM', 'LAND_ORC_BULLETS', 'LAND_ORC_BULLETS_V55',
           'LAND_ORC_APPROVAL_V55', 'LAND_ORC_FINDINGS_V55', 'LAB_LAND_ORC_BULLETS', 'CCJIN')

# The ccjin command, spelled once: every role value that names it reads this, so the texts cannot drift apart.
CCJIN = "ccjin"

_PROCESS_RULE_OPENING = (
    "## Your work, and what is not yours\n\n"
    "Your work is this team's product. How work is built, tested, gated, committed, pushed and landed is process, and "
    "process is team codeteam's: the harness (codeteam, the agent catalog, role and agent files, `.claude` settings, "
    "rules and hooks, herdr) and also any process machinery inside your repo (git hooks, gate and push-check scripts, "
    "test-runner wrappers, Makefile guard targets). Never build or change process yourself, and never write a ruling "
    "that adds a mechanical check. ")
_PROCESS_RULE_ROUTE = (
    "When something in the process is slow, wrong or missing (a stage, a gate, a lane cut, a check rule, a team's "
    "setup or a bug in the tools), {orc} sends one REQUEST to creator with what is wrong, the evidence and the cost")
_PROCESS_RULE_TAIL = (
    "\n- Creator lists it for Bob; only what Bob approves is acted on.\n"
    "- The mission never waits on it: go around a tool problem and keep building.\n"
    "Lanes tell {orc}; then carry on with the product.")
PROCESS_RULE = (_PROCESS_RULE_OPENING + _PROCESS_RULE_ROUTE + ": `{say} {orc} REQUEST creator \"<text>\"`."
                + _PROCESS_RULE_TAIL)
# For a tool checkout that no team in TOOL_DIR/teams has as its repo: no owner manifest carries a say line.
PROCESS_RULE_NO_OWNER = _PROCESS_RULE_OPENING + _PROCESS_RULE_ROUTE + "." + _PROCESS_RULE_TAIL
PROCESS_RULE_CODETEAM = (
    "## Requests from other teams\n\n"
    "Requests from other teams reach you only through creator, marked Bob-approved, and each one rides an in-flight "
    "mission as a small patch. One sent to you directly is pointed to creator and not worked.\n"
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

# SPEC v5.5 §2, §7-§8, §21: each zone's squash goes up through its approver ({approval}, LAND_ORC_APPROVAL_V55) and
# Nagatha; the spec has no step that queues or holds landings.
LAND_ORC_BULLETS_V55 = (
    "- Work lands one zone squash at a time (v5.5). Each zone joins its requests, runs its zone integration tests "
    "(`{land} zit <zone>`) and makes one squash (`{land} squash <zone>`), which {approval} "
    "The step that makes code public is the only security gate (rule 12): where a team has a "
    "Backporter, a session outside this repo that a promote's PUSHED tells to ship, it is that Backporter; a "
    "public release of a fork or tool would be another. No such gate is built in this repo, and on a team with "
    "no Backporter, or in a flow with no promote, nothing here hands code to one. A security finding holds "
    "nothing on the private branches. "
    "{findings} Nagatha lands approved squashes on integration "
    "with the landing script and publishes them to the base (G6-G8). You do not sequence or hold landings.\n"
    "- A zone that needs another zone's change asks you; you send it to the owning zone as a work order. It reaches "
    "the waiting zone when that squash is published and the zones are moved onto the new base. No zone ever takes "
    "another's unfinished work.")

# LAND_ORC_BULLETS_V55's {approval}, by approval_mode: Kong approves, or the landing tool does (SPEC v5.5 §21.2,
# §21.3).
LAND_ORC_APPROVAL_V55 = {
    "kong": ("goes to Kong. Kong approves it (G5); a security finding never holds that approval or a landing: Kong "
             "raises it to you at once with its severity, file:line and owning zone and records it once the squash is "
             "published, and it becomes a FIX-FORWARD request in that zone."),
    "scripted": ("the landing tool approves itself once it would merge onto integration cleanly and, on a ccjin team, "
                 f"`{CCJIN} proven` passes on it (G5); no seat reviews a squash before it lands. A security finding "
                 "never holds that approval or a landing: the checks after each publish file it in the owning zone "
                 "with its severity and file:line, where it becomes a FIX-FORWARD request, and Kong raises it to you."),
}

# LAND_ORC_BULLETS_V55's {findings}, by review_mode: the manifest's `review`, or "scripted" when the landing tool
# approves (SPEC v5.5 §21), where `review` is ignored.
LAND_ORC_FINDINGS_V55 = {
    "scripted": ("No finding sends a squash back before it lands: after each publish the landing tool's checks and "
                 "reviews file every finding as a FIX-FORWARD request in its zone (SPEC v5.5 §21.3); only a squash "
                 "the tool does not approve or failing landing tests stop a squash."),
    "send-back": "Other findings go back to the zone's coordinator and nothing lands.",
    "fix-forward": ("Kong sends no other finding back either, an evidence-missing finding (a test not shown: a test "
                    "that does not prove what it claims, or a named case with no test; a missing receipt is not one) "
                    "included: he approves the squash, and after the publish files each code finding as a "
                    "FIX-FORWARD request in its zone; only a merge conflict or failing landing tests stop a squash."),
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

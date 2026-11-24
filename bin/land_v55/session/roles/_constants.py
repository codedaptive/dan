"""bin/codeteam's module-level values of its roles section (settings, texts, caches), in its source order, kept in one
file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('PROCESS_RULE', 'PROCESS_RULE_CODETEAM', 'LAND_ORC_BULLETS', 'LAND_ORC_BULLETS_V55', 'LAB_LAND_ORC_BULLETS',
           'SETTLED_HEADER',)

PROCESS_RULE = (
    "## Your work, and what is not yours\n\n"
    "Your work is this team's product. How work is built, tested, gated, committed, pushed and landed is process, and "
    "process is team codeteam's: the harness (codeteam, the agent catalog, role and agent files, `.claude` settings, "
    "rules and hooks, herdr) and also any process machinery inside your repo (git hooks, gate and push-check scripts, "
    "test-runner wrappers, Makefile guard targets). Never build or change process yourself, and never write a ruling "
    "that adds a mechanical check. When something in the process is slow, wrong or missing, {orc} sends team codeteam "
    "one REQUEST with the problem, the evidence and what it costs: `{say} {orc} REQUEST Orc-Codeteam \"<text>\"`. "
    "Team codeteam brings it to Bob, who decides. Lanes tell {orc}; then carry on with the product.")
PROCESS_RULE_CODETEAM = (
    "## Requests from other teams\n\n"
    "Other teams' orchestrators send you process requests (build, test, gate, commit, push, landing). Each one goes "
    "to Bob for a decision before any work: put it to him with the problem, the evidence, the cost and your "
    "recommendation. Never implement one he has not approved, and never let a team build process in its own repo.")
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
    "Other findings go back to the zone's coordinator and nothing lands. Nagatha lands approved squashes on integration "
    "with the landing script and publishes them to the base (G6-G8). You do not sequence or hold landings.\n"
    "- A zone that needs another zone's change asks you; you send it to the owning zone as a work order. It reaches "
    "the waiting zone when that squash is published and the zones are moved onto the new base. No zone ever takes "
    "another's unfinished work.")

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
SETTLED_HEADER = """# Settled by spec

Decisions the specs, rulings and house rules already settle, so nobody asks the user. One entry per
decision, numbered S-1, S-2, ... and never renumbered. The orchestrator writes an entry when it
confirms or amends a coordinator's recommendation; the designer writes one when a question it was
sent turns out settled. Check this file before asking.

Entry form:

    ## S-<n>. <the decision, one line>
    - Date / asker / decided by: <date> / <session> / <who> (confirmed | amended)
    - Question: <one line>
    - Answer: <one or two lines>
    - Settled by: <doc:line (section)>, <ruling number>
    - Gap: none | <doc section, sent to its owner>
"""

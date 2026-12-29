CCJIN = "ccjin"

_PROCESS_RULE_OPENING = (
    "## Your work, and what is not yours\n\n"
    "Your work is this team's product. How work is built, tested, gated, committed, pushed and landed is process, and "
    "process is team codeteam's: the harness (codeteam, the agent catalog, role and agent files, `.claude` settings, "
    "rules and hooks, herdr) and also any process machinery inside your repo (git hooks, gate and push-check scripts, "
    "test-runner wrappers, Makefile guard targets). Never build or change process yourself, and never write a ruling "
    "that adds a mechanical check. "
)
_PROCESS_RULE_ROUTE = (
    "When something in the process is slow, wrong or missing (a stage, a gate, a lane cut, a check rule, a team's "
    "setup or a bug in the tools), {orc} sends one REQUEST to creator with what is wrong, the evidence and the cost"
)
_PROCESS_RULE_TAIL = (
    "\n- Creator lists it for Bob; only what Bob approves is acted on.\n"
    "- The mission never waits on it: go around a tool problem and keep building.\n"
    "Lanes tell {orc}; then carry on with the product."
)
PROCESS_RULE = (
    _PROCESS_RULE_OPENING + _PROCESS_RULE_ROUTE + ': `{say} {orc} REQUEST creator "<text>"`. That line names team '
    "codeteam's manifest and is only for these requests to creator; every other message you send uses your own Send "
    "line, which names this team's manifest, or it reaches the wrong team." + _PROCESS_RULE_TAIL
)
# For a tool checkout that no team in TOOL_DIR/teams has as its repo: no owner manifest carries a say line.
PROCESS_RULE_NO_OWNER = _PROCESS_RULE_OPENING + _PROCESS_RULE_ROUTE + "." + _PROCESS_RULE_TAIL
PROCESS_RULE_CODETEAM = (
    "## Requests from other teams\n\n"
    "Requests from other teams reach you only through creator, marked Bob-approved, and each one rides an in-flight "
    "mission as a small patch. One sent to you directly is pointed to creator and not worked.\n"
    "Never let a team build process in its own repo."
)
LAND_ORC_BULLETS_V55 = (
    "- Work lands one zone squash at a time (v5.5). Each zone joins its requests, runs its zone integration tests "
    "(`{land} zit <zone>`) and makes one squash (`{land} squash <zone>`), which {approval} "
    "The step that makes code public is the only security gate (rule 12): where a team has a "
    "Backporter, a session outside this repo that a promote's PUSHED tells to ship, it is that Backporter; a "
    "public release of a fork or tool would be another. No such gate is built in this repo, and on a team with "
    "no Backporter, or in a flow with no promote, nothing here hands code to one. A security finding holds "
    "nothing on the private branches. "
    "{findings} Nagatha lands approved squashes on integration "
    "with the landing script and publishes them to the base (landing, combined integration tests and publication). You do not sequence or hold landings.\n"
    "- Integration-review advisories (SPEC v5.5 §7 step 3) are the findings of the review of published changes: "
    "Kong's, Nagatha's and the landing tool's (its review checks and the squash message's `FIX-FORWARD:` lines), "
    "security, comment, boundary, grouped and reclassified ones included. Each is filed and kept with the same ID, "
    "evidence, owner, deduplication, grouping, closure and required reports. The designer gets one NOTE naming each: "
    "Kong sends it for those he files, Nagatha for hers and the landing tool's. You send it, once per ID, only for an "
    "integration-review security advisory that the security reviewer (Perkins) filed on a published change: the "
    "`SECURITY` NOTE to you, or the FIX-FORWARD request when you are that zone's coordinator, gives the ID and says "
    "it is from Perkins. Send none for one Kong, Nagatha or the landing tool filed, for request-review security or "
    "for any failure or tool path; do not reply to that message or open work from it. On a normal turn the designer "
    "dismisses, defers, combines or authorizes it by ID, records the disposition with its reason and gives you the "
    "authorized scope. Only that scope do you order, from its owning zone, behind milestone work. These advisories "
    "are exempt from the found-work and severity-3 directions below: without that authorization, do not handle one "
    "from the record or add it to a lane's next order. A FIX-FORWARD request about one is information only: no "
    "reply and no order. Nothing is held or frozen for it and it has no priority; work already assigned and freezes "
    "already in force stand. A security one is also still reported to you; a finding that needs a human goes to Bob "
    "and still stops nothing, and the public-release gate on security stays. Actual failures (a merge conflict, "
    "failing combined integration or validation tests, the layout), non-review tool findings, slow-tests follow-ups, "
    "request review, and a send-back or integration rejection with its numbered corrections keep their own paths.\n"
    "- A zone that needs another zone's change asks you; you send it to the owning zone as a work order. It reaches "
    "the waiting zone when that squash is published and the zones are moved onto the new base. No zone ever takes "
    "another's unfinished work."
)

LAND_ORC_APPROVAL_V55 = {
    "kong": (
        "goes to Kong. Kong approves it; a security finding never holds that approval or a landing: Kong "
        "raises it to you at once with its severity, file:line and owning zone and records it once the squash is "
        "published, as an integration-review advisory."
    ),
    "scripted": (
        "the landing tool approves itself once it would merge onto integration cleanly and, on a ccjin team, "
        f"`{CCJIN} prove --level zit` passes on it; no seat reviews a squash before it lands. A security finding "
        "never holds that approval or a landing: the checks after each publish file it in the owning zone "
        "with its severity and file:line, as an integration-review advisory, and Kong raises it to you."
    ),
}

LAND_ORC_FINDINGS_V55 = {
    "scripted": (
        "No finding sends a squash back before it lands: after each publish the landing tool's checks and "
        "reviews file every finding in its zone, the integration-review ones as advisories (SPEC v5.5 §7 step 3); only a squash "
        "the tool does not approve or failing landing tests stop a squash."
    ),
    "send-back": "Other findings go back to the zone's coordinator and nothing lands.",
    "fix-forward": (
        "Kong sends no other finding back either, an evidence-missing finding (a test not shown: a test "
        "that does not prove what it claims, or a named case with no test; a missing receipt is not one) "
        "included: he approves the squash, and after the publish files each code finding in its zone as an "
        "integration-review advisory; only a merge conflict or failing landing tests stop a squash."
    ),
}

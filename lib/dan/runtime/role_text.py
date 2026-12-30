from dan.paths.program_name import program_name

CCJIN = "ccjin"

TIMING_VERDICTS = (
    "Timing verdicts: round elapsed seconds down to whole tenths before reporting or comparing to a timing target "
    "(2.009 s counts as 2.0 and passes a 2.0 s target). Keep the raw measurement for diagnosis. "
    "Timing verdicts only; no new tests, no release holds."
)

_ADVISORY = "an advisory for the designer"
_ADVISORY_NOTES = (
    "one `FIX-FORWARD <id>` NOTE for each distinct ungrouped advisory and, for a daily or docs group, one NOTE when the "
    "group opens, none for a further member or a duplicate"
)
ADVISORY_FILING = (
    "starts no work: no REQUEST, fix-forward order or daily assignment, no hold and no priority. The finding command "
    f"sends the designer {_ADVISORY_NOTES}. Send the designer no NOTE by hand."
)
_ADVISORY_NOT_WORK = f"(the finding command sends {_ADVISORY_NOTES}; nobody sends it by hand), not a work request"
REVIEWER_FILES_ADVISORY = f"after the publish each code finding is filed as {_ADVISORY} {_ADVISORY_NOT_WORK}"
TOOL_FILES_ADVISORY = (
    f"after the publish the landing tool's checks and reviews file each finding as {_ADVISORY} {_ADVISORY_NOT_WORK}"
)
ZONE_ADVISORY = f"Each is {_ADVISORY} and makes no work for you (Integration review advisories, below)."
_ORC_ADVISORY = "an advisory for {designer} that starts no work"

_PROCESS_RULE_OPENING = (
    "## Your work, and what is not yours\n\n"
    "Your work is this team's product. How work is built, tested, gated, committed, pushed and landed is process, and "
    f"process is team {program_name('codeteam')}'s: the harness ({program_name('codeteam')}, the agent catalog, "
    "role and agent files, `.claude` settings, "
    "rules and hooks, herdr) and also any process machinery inside your repo (git hooks, gate and push-check scripts, "
    "test-runner wrappers, Makefile guard targets). Never build or change process yourself, and never write a ruling "
    "that adds a mechanical check. "
)
_PROCESS_RULE_ROUTE = (
    "When something in the process is slow, wrong or missing (a stage, a gate, a lane cut, a check rule, a team's "
    "setup or a bug in the tools), {orc} sends one REQUEST to creator with what is wrong, the evidence and the cost"
)
_PROCESS_RULE_TAIL = (
    "\n- Creator lists it for the product's owner; only what the owner approves is acted on.\n"
    "- The mission never waits on it: go around a tool problem and keep building.\n"
    "Lanes tell {orc}; then carry on with the product."
)
PROCESS_RULE = (
    _PROCESS_RULE_OPENING + _PROCESS_RULE_ROUTE + ': `{say} {orc} REQUEST creator "<text>"`. That line is only for '
    "these requests to creator; every other message you send uses your own Send line." + _PROCESS_RULE_TAIL
)
PROCESS_RULE_NO_OWNER = _PROCESS_RULE_OPENING + _PROCESS_RULE_ROUTE + "." + _PROCESS_RULE_TAIL
PROCESS_RULE_OTHER_TEAMS = (
    "## Requests from other teams\n\n"
    "Requests from other teams reach you only through creator, marked approved by the product's owner, and each one rides an "
    "in-flight mission as a small patch. One sent to you directly is pointed to creator and not worked.\n"
    "Never let a team build process in its own repo."
)
LAND_ORC_BULLETS_V55 = (
    "- Work lands one zone squash at a time (v5.5). Each zone joins its requests, runs its zone integration tests "
    "(`{land} zit <zone>`) and makes one squash (`{land} squash <zone>`), which {approval} "
    "The step that makes code public is the only security gate (rule 12): "
    "on a team with `main` and `candidate` it is the Backporter's publish of `candidate` to `main`, "
    "which refuses, moving nothing, while any security finding is open on a change in `main..candidate`, "
    "and on the Backporter's own refusal (an open severity-1 finding or validation failure there); "
    "a public release of a fork or tool would be another. "
    "A security finding holds "
    "nothing on the private branches. "
    "{findings} {lander} lands approved squashes on integration "
    "with the landing script and runs the combined integration tests and publishes them to the base. You do not sequence or hold landings.\n"
    "- A zone that needs another zone's change asks you; you send it to the owning zone as a work order. It reaches "
    "the waiting zone when that squash is published and the zones are moved onto the new base. No zone ever takes "
    "another's unfinished work."
)

LAND_ORC_APPROVAL_V55 = {
    "kong": (
        "goes to {reviewer}. {reviewer} approves it in approval review; a security finding never holds that approval or a landing: {reviewer} "
        "raises it to you at once with its severity, file:line and owning zone and records it once the squash is "
        "published, as " + _ORC_ADVISORY + "."
    ),
    "scripted": (
        "the landing tool approves itself once it would merge onto integration cleanly{scripted_proof}, in approval review; "
        "no seat reviews a squash before it lands. A security finding "
        "never holds that approval or a landing: the checks after each publish file it in the owning zone "
        "with its severity and file:line, as " + _ORC_ADVISORY + ", and {reviewer} raises it to you."
    ),
}

LAND_ORC_FINDINGS_V55 = {
    "scripted": (
        "No finding sends a squash back before it lands: after each publish the landing tool's checks and "
        "reviews file every finding in its zone as " + _ORC_ADVISORY + " (SPEC v5.5 §21.3); only a squash "
        "the tool does not approve or failing landing tests stop a squash."
    ),
    "send-back": "Other findings go back to the zone's coordinator and nothing lands.",
    "fix-forward": (
        "{reviewer} sends no other finding back either, an evidence-missing finding (a test not shown: a test "
        "that does not prove what it claims, or a named case with no test; a missing receipt is not one) "
        "included: he approves the squash, and after the publish files each code finding in its zone as "
        + _ORC_ADVISORY + "; only a merge conflict or failing landing tests stop a squash."
    ),
}

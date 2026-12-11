from __future__ import annotations

# The ccwuji words the v5.5 roles and texts carry, one text per key. A key whose text is "" is still a key: the
# templates carry its `{{name}}` placeholder, and render fills it with nothing.
_WORDS = {
    "vcs": "ccwuji",
    "zone_folder_kind": "a ccwuji zone folder",
    "request_folder_kind": "a sparse ccwuji folder",
    "lead_verbs": "`ccwuji status`, `ccwuji log`, `git diff`, `git log`, `ccwuji save \"<sentence>\"` on its own units",
    "verb_resolve": "`ccwuji resolve`",
    "lead_never": ("Never `ccwuji join`, `ccwuji need`, `ccwuji snapshot`, `ccwuji folder` or a landing verb: "
                   "the commands above do those steps."),
    "vcs_rule": (
        "- In a folder of your own you run `ccwuji save \"<sentence>\"`, `ccwuji absorb` and "
        "`ccwuji resolve`, and the reads `ccwuji status`, `ccwuji log`, `git diff` and `git log`; every other ccwuji "
        "verb moves a branch, a folder or a record and is the landing script's. A question no document answers you "
        "decide and carry on; your save sentence then ends with `Chose: <what and why>` on the same line."),
    "kong_fold": (
        "Then the landing script folds your fix, and only it, into the squash that is out, keeping its "
        "`Wuji-Change-Id`; work joined to the zone since the squash stays out. You run the fold through the landing "
        "script, never as a ccwuji verb; its command is not built yet (Wuji's verb behind it is still to come). The "
        "fold edits the squash, so like a rework it waits until none of the zone's request folders is open. Then the "
        "fix's folder is removed."),
    "fix_diff": " (`ccwuji rereview`)",
    "squash_change_id": (" (a squash's change ID is the value of its `Wuji-Change-Id` trailer; an approval records "
                         "it with the commit ID)"),
    "hidden_commit": "",
    "verb_save": "`ccwuji save \"<sentence>\"`",
    "vcs_rule_zone": (
        "Every ccwuji call, yours and your leads', runs `ccwuji` itself. In its own folder "
        "an agent runs `ccwuji save \"<sentence>\"`, `ccwuji absorb` and `ccwuji resolve`, and the reads "
        "`ccwuji status`, `ccwuji log`, `git diff` and `git log`. Every other ccwuji verb moves a branch, a folder "
        "or a record and is the landing script's (`ccwuji snapshot` is the end-of-turn hook's): you run no "
        "`ccwuji join`, `ccwuji need`, `ccwuji folder` or landing verb; the commands below do those steps. A question "
        "no document answers, the agent decides and carries on; its save sentence then ends with "
        "`Chose: <what and why>` on the same line, since save takes one line: "
        "`ccwuji save \"<sentence> Chose: <what and why>\"`."),
    "verb_absorb": "`ccwuji absorb`",
    "join_fold": "",
    "squash_fold": "",
}


def history_words(t) -> dict[str, str]:
    """The history-tool words of the v5.5 roles and texts: the ccwuji words for every team, whatever t's manifest
    holds (SPEC v5.5 §11 step 7: every team is on ccwuji, and a manifest without `[land] history` means ccwuji)."""
    return dict(_WORDS)

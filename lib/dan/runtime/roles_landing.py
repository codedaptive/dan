from __future__ import annotations

from pathlib import Path

from dan.manifest.landing import landing
from dan.ports.session import RuntimePorts, Session
from dan.runtime.policy import (
    approval_mode,
    review_mode,
)


def land_template(ports: RuntimePorts, t, folder: Path, stem: str) -> Path | None:
    """The landing role template for `stem` in `folder`: `<stem>-v55-scripted.md` first when the landing tool approves
    (approval_mode "scripted") and it exists, then `<stem>-v55.md` when it exists; None when the team does not land or
    neither exists (the assistant caller falls back to `<stem>.md`; the lane caller refuses)."""
    if not landing(t):
        return None
    names = [f"{stem}-v55.md"]
    if approval_mode(t) == "scripted":
        names.insert(0, f"{stem}-v55-scripted.md")
    return next((folder / n for n in names if ports.files.exists(folder / n)), None)


_APPROVAL_V55 = {
    "send-back": "approved by Kong and landed by Nagatha; findings go back to the zone's coordinator.",
    "fix-forward": ("approved by Kong and landed by Nagatha; Kong sends no findings back: each integration-review "
                    "code finding filed after the publish is an advisory. The designer gets one NOTE naming it, and "
                    "the FIX-FORWARD request its filing posts to the zone's coordinator is information only."),
    "scripted": ("approved by the landing tool and landed by Nagatha; no finding goes back before it lands: "
                 "each integration-review finding filed after the publish is an advisory. The designer gets one "
                 "NOTE naming it, and a FIX-FORWARD request about it is information only."),
}


def landing_note(t) -> str:
    """The branch paragraph of a landing team's roles; empty for a team that does not land with codeteam-land. It
    names who approves a squash and how findings travel, by review_mode (scripted: the landing tool)."""
    if not landing(t):
        return ""
    return ("\n\nOn a team that lands with codeteam-land (branch flow v5.5, `docs/design/SPEC-branch-flow-v5.5.md`): "
            f"`{t.base}` holds proven code and moves only when the landing script publishes a squash (publication); "
            f"`{t.integration}` is where one approved squash at a time is landed and tested (landing and combined integration tests). Each zone's "
            "work goes up as one squash, " + _APPROVAL_V55[review_mode(t)]
            + " A publish is the last step; `validate-run` tests the tip of "
            f"`{t.base}` and failures are fixed forward. Only the landing script moves `{t.base}` and "
            f"`{t.integration}`; nobody commits on them.")


def landing_promotion_v55(session: Session, t) -> str:
    """The orchestrator's "Moving work up" under SPEC v5.5: orc is a zone like the others, and a publish is the last
    step. Its squash goes to Kong, or, when the landing tool approves (approval_mode "scripted", SPEC v5.5 §21), to
    no seat."""
    L = land_cmd(session, t)
    scripted = approval_mode(t) == "scripted"
    whose = "your own work, the designer's and Nagatha's" if t.designers() else "your own work and Nagatha's"
    yours = ("The designer cuts and joins its own request folders; the orc zone's" if t.designers() else
             "The orc zone's")
    return (f"`{t.base}` moves only when the landing script publishes an approved squash; a publish is the last step. "
            f"`{L} validate-run` tests the tip of `{t.base}` afterwards, and a failure opens a fix work order for the "
            "zone of the squash that broke it (fix forward).\n\n"
            f"`orc` is a zone like the others: {whose} (docs, rulings, specs, "
            "shared build files). Its folder is the whole repository, or the --paths you cut it with plus the files "
            "they need, and you are its coordinator. A widen adds the generated files its changed inputs give, where "
            "the manifest's `[land.generated]` table lists them and its `orchestrator_owns` does not name them; a "
            "whole-repository folder already holds them all."
            "\n\n"
            f"1. `{L} wo-cut orc <name> --paths <path> ... "
            '--goal "<what it is for>" --done "<how to tell it is done>"`, '
            f"then edit and {history_words(t)['verb_save']} in that folder. If you change an input of a "
            "generated file (the manifest's `[land.generated]` table), cut with no `--paths` (still with `--goal` "
            "and `--done`) instead; that whole-tree folder already holds every generated file, so run its generator "
            "there before you commit.\n"
            f"2. `{L} join <name>`. Exit 3: rebased onto the moved zone; check again and join again. Exit 2: "
            "conflicted.\n"
            f"3. `{L} zit orc`.\n"
            f"4. `{L} squash orc [-m <message>]` (exit 2: conflicted)"
            + ("; the landing tool approves it itself once it would merge onto integration cleanly (SPEC v5.5 "
               "§21.2), and when it does not, it tells you the conflicted files or the unproven checks.\n"
               "5. No seat reviews it before it lands: after the publish the landing tool's checks and reviews file "
               "their findings; for an integration-review advisory there is no order until the designer authorizes "
               "it (SPEC v5.5 §7 step 3).\n"
               if scripted else
               ", then message Kong \"ready for approval\" with the squash's change ID.\n"
               f"5. Kong reviews it and approves it (`{L} approve <change> <commit>`); what he sends back comes back "
               "to you. An integration-review finding filed after the publish is an advisory: no order until the "
               "designer authorizes it.\n")
            + f"6. Nagatha lands it with the next batch: `{L} land-change` (or `--all`) lands every approved, waiting "
            f"squash together, then `{L} land-verdict pass` or `{L} land-verdict fail --failure \"<file:line what>\"` "
            "gives the batch one verdict. Before landing a single squash she checks whether another is about to be "
            "approved and may wait for it. A conflict or a failure in your code comes back to you with the same "
            "change ID.\n\n"
            f"{yours} `zit`" + (" and `squash` are" if scripted else ", `squash` and the message to Kong are")
            + f" yours. Nobody commits on `{t.base}` or "
            f"`{t.integration}` directly; the guard refuses it.")


def designer_landing(session: Session, t) -> str:
    """The designer's "Committing" section on a landing team; the orc zone's squash goes to Kong, or to no
    seat when the landing tool approves (approval_mode "scripted", SPEC v5.5 §21)."""
    L = land_cmd(session, t)
    return (f"\n\n## Committing (spec v5.5)\n\nYour documents land in zone `orc`, the orchestrator's: "
            f"`{L} wo-cut orc <name> --paths <docs> "
            '--goal "<what it is for>" --done "<how to tell it is done>"` makes a request folder holding those '
            "paths plus the root files, conftest.py files and loaded test files they need. Generated files are "
            "not added at the cut; when the folder is widened (before a check or job submit in it), it also gains "
            "the generated files its changed inputs give, where the manifest's `[land.generated]` table lists "
            "them and its `orchestrator_owns` does not name them. "
            "If you change an input of a generated file, cut with no `--paths` (still with `--goal` and `--done`) "
            "instead; that whole-tree folder already holds every generated file, so run its generator there "
            "before you commit. "
            "Edit and commit in that folder "
            f"({history_words(t)['verb_save']}), then `{L} join <name>`. The orc zone's `zit`"
            + (" and `squash` are " if approval_mode(t) == "scripted" else
               ", `squash` and the message to Kong are ")
            + f"{t.orc_name()}'s. Nobody commits on `{t.base}` or `{t.integration}` directly; the guard refuses it.\n"
            "\n## Integration-review advisories\n\nEach one reaches you as one NOTE naming it (SPEC v5.5 §7 step 3). "
            "On a normal turn, dismiss it, defer it, combine it or authorize it by its ID, and record the "
            "disposition with its reason; this finding holds nothing while it waits. Send "
            f"{t.orc_name()} the scope you authorize, to be ordered behind milestone work. A finding still closes "
            f"when the squash that names it (`squash --fixes`) is published. `{L} findings --open` lists the open "
            "findings.\n")


def land_cmd(session, t) -> str:
    """The team's landing command, the one place role text gets it."""
    return f"{session.TOOL_DIR / 'bin' / 'codeteam-land'} {t.manifest}"


# The ccwuji words the v5.5 roles and texts carry, one text per key. A key whose text is "" is still a key: the
# templates carry its `{{name}}` placeholder, and render fills it with nothing.
_WORDS = {
    "vcs": "ccwuji",
    "zone_folder_kind": "a ccwuji zone folder",
    "request_folder_kind": "a sparse ccwuji folder",
    "lead_verbs": '`ccwuji status`, `ccwuji log`, `git diff`, `git log`, `ccwuji save "<sentence>"` on its own units',
    "verb_resolve": "`ccwuji resolve`",
    "lead_never": (
        "Never `ccwuji join`, `ccwuji need`, `ccwuji snapshot`, `ccwuji folder` or a landing verb: "
        "the commands above do those steps."
    ),
    "vcs_rule": (
        '- In a folder of your own you run `ccwuji save "<sentence>"`, `ccwuji absorb` and '
        "`ccwuji resolve`, and the reads `ccwuji status`, `ccwuji log`, `git diff` and `git log`; every other ccwuji "
        "verb moves a branch, a folder or a record and is the landing script's. A question no document answers you "
        "decide and carry on; your save sentence then ends with `Chose: <what and why>` on the same line."
    ),
    "kong_fold": (
        "Then the landing script folds your fix, and only it, into the squash that is out, keeping its "
        "`Wuji-Change-Id`; work joined to the zone since the squash stays out. You run the fold through the landing "
        "script, never as a ccwuji verb; its command is not built yet (Wuji's verb behind it is still to come). The "
        "fold edits the squash, so like a rework it waits until none of the zone's request folders is open. Then the "
        "fix's folder is removed."
    ),
    "fix_diff": " (`ccwuji rereview`)",
    "squash_change_id": (
        " (a squash's change ID is the value of its `Wuji-Change-Id` trailer; an approval records "
        "it with the commit ID)"
    ),
    "hidden_commit": "",
    "verb_save": '`ccwuji save "<sentence>"`',
    "vcs_rule_zone": (
        "Every ccwuji call, yours and your leads', runs `ccwuji` itself. In its own folder "
        'an agent runs `ccwuji save "<sentence>"`, `ccwuji absorb` and `ccwuji resolve`, and the reads '
        "`ccwuji status`, `ccwuji log`, `git diff` and `git log`. Every other ccwuji verb moves a branch, a folder "
        "or a record and is the landing script's (`ccwuji snapshot` is the end-of-turn hook's): you run no "
        "`ccwuji join`, `ccwuji need`, `ccwuji folder` or landing verb; the commands below do those steps. A question "
        "no document answers, the agent decides and carries on; its save sentence then ends with "
        "`Chose: <what and why>` on the same line, since save takes one line: "
        '`ccwuji save "<sentence> Chose: <what and why>"`.'
    ),
    "verb_absorb": "`ccwuji absorb`",
    "join_fold": "",
    "squash_fold": "",
}


def history_words(t) -> dict[str, str]:
    """The history-tool words of the v5.5 roles and texts: the ccwuji words for every team, whatever t's manifest
    holds (SPEC v5.5 §11 step 7: every team is on ccwuji, and a manifest without `[land] history` means ccwuji)."""
    return dict(_WORDS)

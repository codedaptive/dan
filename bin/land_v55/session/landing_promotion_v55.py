from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def landing_promotion_v55(t) -> str:
    """The orchestrator's "Moving work up" under SPEC v5.5: orc is a zone like the others, and a publish is the last
    step. Its squash goes to Kong, or, when the landing tool approves (approval_mode "scripted", SPEC v5.5 §21), to
    no seat."""
    L = host.land_cmd(t)
    scripted = host.approval_mode(t) == "scripted"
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
            f"then edit and {host.history_words(t)['verb_save']} in that folder. If you change an input of a "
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
               "each finding as a FIX-FORWARD request (SPEC v5.5 §21.3).\n" if scripted else
               ", then message Kong \"ready for approval\" with the squash's change ID.\n"
               f"5. Kong reviews it and approves it (`{L} approve <change> <commit>`); his findings come back to you.\n")
            + f"6. Nagatha lands it with the next batch: `{L} land-change` (or `--all`) lands every approved, waiting "
            f"squash together, then `{L} land-verdict pass` or `{L} land-verdict fail --failure \"<file:line what>\"` "
            "gives the batch one verdict. Before landing a single squash she checks whether another is about to be "
            "approved and may wait for it. A conflict or a failure in your code comes back to you with the same "
            "change ID.\n\n"
            f"{yours} `zit`" + (" and `squash` are" if scripted else ", `squash` and the message to Kong are")
            + f" yours. Nobody commits on `{t.base}` or "
            f"`{t.integration}` directly; the guard refuses it.")

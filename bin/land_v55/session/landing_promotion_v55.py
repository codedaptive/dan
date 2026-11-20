from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def landing_promotion_v55(t) -> str:
    """The orchestrator's "Moving work up" under SPEC v5.5: orc is a zone like the others, and a publish is the last
    step."""
    L = f"codeteam-land {t.manifest}"
    say = t.cmd("say")
    g = t.guard or t.orc_name()  # the fallback bin/codeteam's render map uses for {{guard}}
    return (f"`{t.base}` moves only when the landing script publishes an approved squash; a publish is the last step. "
            f"`{L} validate-run` tests the tip of `{t.base}` afterwards, and a failure opens a fix work order for the "
            "zone of the squash that broke it (fix forward).\n\n"
            "`orc` is a zone like the others: your own work, the designer's and Nagatha's (docs, rulings, specs, "
            "shared build files). Its folder is the whole repository, and you are its coordinator.\n\n"
            f"1. `{L} wo-cut orc <name> --paths <path> ...`, then edit and `jj commit` in that folder.\n"
            f"2. `{L} join <name>`. Exit 3: rebased onto the moved zone; check again and join again. Exit 2: "
            "conflicted.\n"
            f"3. `{L} zit orc`.\n"
            f"4. `{L} squash orc [-m <message>]` (exit 2: conflicted), then ask Kong for approval in one message "
            "marked fresh (the loop clears his session before delivering it). The message is his whole brief; put "
            f"the squash's change ID in each `<change>`: `{say} general {t.orc_name()} --fresh REQUEST {g} "
            f"\"ready for approval: <change> (zone orc). Read it: {L} show <change>. Your latest verdict and "
            f"findings on it: {L} findings <change> --by {g}. Approve: {L} approve <change> <commit>.\"`\n"
            f"5. Kong reviews it and approves it (`{L} approve <change> <commit>`); his findings come back to you.\n"
            f"6. Nagatha lands it with the next batch: `{L} land-change` (or `--all`) lands every approved, waiting "
            f"squash together, then `{L} land-verdict pass` or `{L} land-verdict fail --failure \"<file:line what>\"` "
            "gives the batch one verdict. Before landing a single squash she checks whether another is about to be "
            "approved and may wait for it. A conflict or a failure in your code comes back to you with the same "
            "change ID.\n\n"
            "The designer cuts and joins its own request folders; the orc zone's `zit`, `squash` and the message to "
            f"Kong are yours. Nobody commits on `{t.base}` or `{t.integration}` directly; the guard refuses it.")

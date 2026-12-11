from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def designer_landing(t) -> str:
    """The designer's "Committing" section on a landing team; under v5.5 the orc zone's squash goes to Kong, or to no
    seat when the landing tool approves (approval_mode "scripted", SPEC v5.5 §21)."""
    L = host.land_cmd(t)
    # SPEC v5.5 §2: the designer's documents are orc zone work; the zone's squash is the orchestrator's.
    if host.land_v55(t):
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
                f"({host.history_words(t)['verb_save']}), then `{L} join <name>`. The orc zone's `zit`"
                + (" and `squash` are " if host.approval_mode(t) == "scripted" else
                   ", `squash` and the message to Kong are ")
                + f"{t.orc_name()}'s. Nobody commits on `{t.base}` or `{t.integration}` directly; the guard refuses it.\n")
    return (f"\n\n## Committing (spec v5)\n\nYour documents land like any change: `{L} wo-cut orc <name>`, "
            f"edit and commit in that tree, `{L} land <name>`. Nobody commits on "
            + (f"`{t.base}`" if getattr(t, "lab", False) else f"`{t.base}` or `{t.integration}`")  # a lab has one branch
            + " directly; the guard refuses it.\n")

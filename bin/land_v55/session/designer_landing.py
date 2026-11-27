from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def designer_landing(t) -> str:
    """The designer's "Committing" section on a landing team."""
    L = f"codeteam-land {t.manifest}"
    # SPEC v5.5 §2: the designer's documents are orc zone work; the zone's squash is the orchestrator's (S-9).
    if host.land_v55(t):
        return (f"\n\n## Committing (spec v5.5)\n\nYour documents land in zone `orc`, the orchestrator's: "
                f"`{L} wo-cut orc <name> --paths <docs>` makes a request folder holding those paths plus the root "
                "files, conftest.py files and loaded test files they need. Edit and commit in that folder "
                f"(`jj commit`), then `{L} join <name>`. The orc zone's `zit`, `squash` and the message to Kong are "
                f"{t.orc_name()}'s. Nobody commits on `{t.base}` or `{t.integration}` directly; the guard refuses it.\n")
    return (f"\n\n## Committing (spec v5)\n\nYour documents land like any change: `{L} wo-cut orc <name>`, "
            f"edit and commit in that tree, `{L} land <name>`. Nobody commits on "
            + (f"`{t.base}`" if getattr(t, "lab", False) else f"`{t.base}` or `{t.integration}`")  # a lab has one branch (D461)
            + " directly; the guard refuses it.\n")

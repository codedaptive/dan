from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def init_plan(t, new: bool) -> list[str]:
    """The --dry-run lines for init's steps from docs/new-team.md (hand steps, agents, the base checkout's CodeGraph
    pin, designer homes, the seams still to run, HALTED, check-team), in the order cmd_init runs them."""
    designers = [t.assistant_home(n) for n, a in t.assistants.items()
                 if a.get("role") == "designer" and not t.managed(n)]
    return ["  would check the hand steps: mission, repo and gh, ~/.claude settings",
            f"  would run generate.py {t.manifest.stem} --install {t.root}",
            f"  would pin and seed the base checkout {t.repo} in CodeGraph",
            *(f"  would make the designer's home {home}" for home in designers if not home.exists()),
            *(f"  would print: still to run: {line}" for line in host.still_to_run(t)),
            *([f"  would write {t.home / 'HALTED'}"] if new else []),
            f"  would run codeteam-check-team {t.manifest}"]

from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def init_plan(t, new: bool) -> list[str]:
    """The --dry-run lines for init's steps from docs/new-team.md (hand steps, agents, designer homes, land's entries,
    the herdr plugin listing, HALTED, check-team), in the order cmd_init runs them, except HALTED, which cmd_init
    writes before land's entries. The agents line names
    host.TOOL_DIR/agents-bundle when the manifest has no claude_source and that folder exists, since install_catalog
    then leaves the install to seed_claude_home; otherwise it names generate.py."""
    bundle = host.TOOL_DIR / "agents-bundle"
    designers = [t.assistant_home(n) for n, a in t.assistants.items()
                 if a.get("role") == "designer" and not t.managed(n)]
    return ["  would check the hand steps: mission, repo and gh, ~/.claude settings",
            (f"  would install the agents from {bundle} (no claude_source)" if not t.claude_source and bundle.is_dir()
             else f"  would run generate.py {t.manifest.stem} --install {t.root}"),
            *(f"  would make the designer's home {home}" for home in designers if not home.exists()),
            *(f"  would run {host.land_cmd(t)} {' '.join(verb)}" for verb in host.land_entries(t)),
            f"  would add {t.manifest} to the herdr plugin's teams.toml",
            *([f"  would write {t.home / 'HALTED'}"] if new else []),
            f"  would run codeteam-check-team {t.manifest}"]

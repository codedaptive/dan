# Team initialization

- The Codex config copy takes only this team's hook trust and `[tui]` from the approval profile, trusts the listed folders, and refuses any other change — tests/runtime/test_v55_codex_trust_copy.py::test_codex_config
- Hand checks report the first missing prerequisite in setup order — tests/runtime/test_init_hand_steps.py::test_hand_step_missing
- Initialization runs landing entries in order and stops on failure — tests/runtime/integration/test_v55_setup.py::test_land_entry_order
- Catalog setup preserves its install and skip choices — tests/runtime/integration/test_v55_setup.py::test_install_catalog
- Disabled or unreachable remotes report the missing prerequisite — tests/runtime/integration/test_v55_setup.py::test_repo_access_missing
- Launch regeneration rewrites every orchestrator, managed assistant and lane launch script with the 2.x status line, writes none for a Codex seat and warns naming it, leaves an external assistant's script alone, and carries on past a refused model — tests/runtime/integration/test_v55_init_launch_lines.py::test_regenerate_launch
- Initialization, dry run included, stops before writing and names each managed Codex seat unless the installer's record approves Codex — tests/runtime/test_v55_codex_install_refusal.py::test_cmd_init_checks_codex_install
- Initialization carries and names each available 1.x handoff unless the seat already has a 2.x handoff — tests/runtime/test_init_carry_handoffs.py::test_carry_handoffs
- Initialization refuses a team whose seat cannot read its carried handoff, naming each such seat and the reason, and carries nothing — tests/runtime/test_init_carry_handoffs.py::test_carry_handoffs_refuses_unreadable
- A team with a Codex seat gets its plugin and seat profiles, and init stops with the approval command while the current hooks are unapproved; after a person's approval a rerun copies the trust and records the hash — tests/runtime/integration/test_v55_codex_approval.py::test_codex_approval
- Fresh and rewritten team Codex config trusts exactly the launch folders in `[projects]`, dropping others on rewrite — tests/runtime/integration/test_v55_codex_approval.py::test_codex_approval
- A Claude-only team gets no Codex files — tests/runtime/integration/test_v55_codex_approval.py::test_codex_approval_claude_team_unchanged

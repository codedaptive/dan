# Team initialization

- Hand checks report the first missing prerequisite in setup order — tests/runtime/test_init_hand_steps.py::test_hand_step_missing
- Initialization runs landing entries in order and stops on failure — tests/runtime/integration/test_v55_setup.py::test_land_entry_order
- Catalog setup preserves its install and skip choices — tests/runtime/integration/test_v55_setup.py::test_install_catalog
- Disabled or unreachable remotes report the missing prerequisite — tests/runtime/integration/test_v55_setup.py::test_repo_access_missing
- Launch regeneration rewrites every orchestrator, managed assistant and lane launch script with the 2.x status line, leaves an external assistant's script alone, and carries on past a refused model — tests/runtime/integration/test_v55_init_launch_lines.py::test_regenerate_launch
- Initialization carries and names each available 1.x handoff unless the seat already has a 2.x handoff — tests/runtime/test_init_carry_handoffs.py::test_carry_handoffs
- Initialization refuses a team whose seat cannot read its carried handoff, naming each such seat and the reason, and carries nothing — tests/runtime/test_init_carry_handoffs.py::test_carry_handoffs_refuses_unreadable

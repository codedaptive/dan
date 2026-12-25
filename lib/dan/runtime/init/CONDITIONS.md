# Team initialization

- New teams fill missing manifest answers from install defaults and create only missing branches at HEAD — tests/runtime/integration/test_v55_init_branches_answers.py::test_branch_step; a blank [branches] main is replaced by one main = "main" line and the branch is made at HEAD, with no empty branch name passed to git — tests/runtime/integration/test_init_blank_main.py::test_branch_step_blank_main
- Lane discovery uses HEAD when the base is missing and otherwise requires a base checkout — tests/runtime/integration/test_v55_init_branches_answers.py::test_discovery_ref

- Hand checks report the first missing prerequisite in setup order — tests/runtime/integration/test_init_hand_steps.py::test_hand_step_missing
- Initialization runs landing entries in order and stops on failure — tests/runtime/integration/test_v55_setup.py::test_land_entry_order
- Catalog setup preserves its install and skip choices — tests/runtime/integration/test_v55_setup.py::test_install_catalog
- Disabled or unreachable remotes report the missing prerequisite — tests/runtime/integration/test_v55_setup.py::test_repo_access_missing

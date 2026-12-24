# Team checks

- A Dan entry at the top of ~/devlop fails the check, naming its path and owning lane — tests/runtime/integration/test_v55_check_team_devlop_root.py::test_check_team_devlop_root
- Runner diagnostics retain their labels — tests/runtime/integration/test_v55_companions.py::test_check_runner_labels
- Installed versions are compared with the latest release tag without changing failure counts — tests/runtime/integration/test_v55_companions.py::test_tool_versions
- A worktree holds the integration branch only when its branch line names that exact branch, and the holder may be only the base checkout or the team's integration folder (integration_folder_path from the manifest, expanded and resolved), each compared by its real path — tests/runtime/integration/test_v55_check_team_integration_holder.py::test_check_team_integration_holder

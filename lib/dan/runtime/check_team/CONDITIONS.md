# Team checks

- Runner diagnostics retain their labels — tests/runtime/test_v55_companions.py::test_check_runner_labels
- With no uid, runner checks call no launchctl and report no FIX — tests/runtime/test_v55_check_team_uid.py::test_check_team_runner_uid
- Installed versions are compared with the latest release tag without changing failure counts — tests/runtime/test_v55_companions.py::test_tool_versions
- Each seat's handoff readability is reported; an unreadable one is a FIX naming the seat and the reason — tests/runtime/test_v55_check_team_handoffs.py::test_check_team_handoff_readability

# def_test_template: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Named def_test_template, not test_template: zone-tool runs pytest over any folder holding a test_*.py
# file, and would collect this file as tests.

TEST_TEMPLATE = "make --no-print-directory zone-test-one DIR={dir} CLASS={cls}"

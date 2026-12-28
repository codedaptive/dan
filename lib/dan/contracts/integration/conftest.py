"""Compose the integration contract suites from statically imported pytest fixtures."""
# ruff: noqa: F401
from dan.contracts.integration.program.test_hc_core import hc_core_terminals, hc_server, hc_server_live
from dan.contracts.integration.program.test_herdr_app import herdr_app
from dan.contracts.integration.program.test_hook_team import hook_team
from dan.contracts.integration.program.test_terminals import hc_opener

# codechi:test zit
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("database", [True, False])
def test_preflight_lookup_cli_indexed(runtime_session, shared_files, tmp_path, database):
    shared_files.ensure_folder(tmp_path / ".codegraph")
    if database:
        shared_files.touch(tmp_path / ".codegraph/codegraph.db")
    runtime_session.record_plan = Mock(return_value=True)
    runtime_session.preflight_lookup = Mock(return_value=(3, "fallback"))
    assert runtime_session.preflight_lookup_cli(str(tmp_path), ["one.py"]) == 0
    assert runtime_session.preflight_lookup.call_args.args[-1] is database

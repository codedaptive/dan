import importlib
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_main", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("argv, cmd, attr, expected", [
    (["<manifest>", "wo-cut", "tooling", "X", "--paths", "tools", "--paths", "tools/AGENTS.md",
      "--paths", "scripts/repo_sync"], "cmd_wo_cut", "paths", ["tools", "tools/AGENTS.md", "scripts/repo_sync"]),
    (["<manifest>", "migrate", "adopt", "--only", "lane", "--only", "exchange"],
     "cmd_migrate", "only", ["lane", "exchange"]),
    (["<manifest>", "migrate", "adopt", "--known-failing", "app", "--known-failing", "lib"],
     "cmd_migrate", "known_failing", ["app", "lib"]),
])
def test_main_repeated_flags(monkeypatch, argv, cmd, attr, expected):
    monkeypatch.setattr(cl, "Team", lambda manifest, create: object())
    run = Mock()
    monkeypatch.setattr(cl, cmd, run)
    cl.main(argv)
    assert getattr(run.call_args.args[1], attr) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

import importlib
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_main", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("argv, expected", [
    (["<manifest>", "wo-cut", "tooling", "X", "--paths", "tools", "--paths", "tools/AGENTS.md",
      "--paths", "scripts/repo_sync"], ["tools", "tools/AGENTS.md", "scripts/repo_sync"]),
])
def test_main_repeated_paths(monkeypatch, argv, expected):
    monkeypatch.setattr(cl, "Team", lambda manifest, create: object())
    cut = Mock()
    monkeypatch.setattr(cl, "cmd_wo_cut", cut)
    cl.main(argv)
    assert cut.call_args.args[1].paths == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

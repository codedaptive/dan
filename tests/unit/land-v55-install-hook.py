import importlib
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_install_hook_ccwuji")


@pytest.mark.parametrize("history", ["jj", "ccwuji"])
def test_install_hook(monkeypatch, tmp_path, capsys, history):
    team = SimpleNamespace(repo=tmp_path, integration="integration", landing="landing",
                           m={"base": "main"}, lab=False, c=lambda name, default: default)
    legacy = tmp_path / "hooks" / "reference-transaction"
    legacy.parent.mkdir()
    legacy.write_text("codeteam-land\n")
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value=history))
    monkeypatch.setattr(cl, "out", Mock(return_value=str(tmp_path)))
    monkeypatch.setattr(cl, "install_union_logs", Mock())
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr(cl, "git", git)
    cl.cmd_install_hook(team, SimpleNamespace())
    out = capsys.readouterr().out
    config = [c for c in git.call_args_list if c.args[1:3] == ("config", "--local")]
    guard = tmp_path / "codeteam-land-guard"
    if history == "jj":
        cl.install_union_logs.assert_called_once()
        assert not legacy.exists()
        assert guard.is_file()
        assert config == [call(team.repo, "config", "--local", "hook.codeteam-land.event", "reference-transaction"),
                          call(team.repo, "config", "--local", "hook.codeteam-land.command", str(guard))]
        assert "installed " in out
    else:
        assert not guard.exists()
        assert config == [call(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.event", check=False),
                          call(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.command", check=False)]
        assert out == "history ccwuji: codeteam-land's config hook removed; Wuji's guard holds the refs\n"

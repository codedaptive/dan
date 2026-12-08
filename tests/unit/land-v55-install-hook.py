import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_install_hook_ccwuji")


@pytest.mark.parametrize("history, leftover", [
    pytest.param("jj", "", id="jj"),
    pytest.param("ccwuji", "", id="ccwuji"),
    pytest.param("ccwuji", "hook.codeteam-land.command /x/guard\n", id="ccwuji-leftover"),
])
def test_install_hook(monkeypatch, tmp_path, capsys, history, leftover):
    team = SimpleNamespace(repo=tmp_path, integration="integration", landing="landing",
                           m={"base": "main"}, lab=False, c=lambda name, default: default)
    legacy = tmp_path / "hooks" / "reference-transaction"
    legacy.parent.mkdir()
    legacy.write_text("codeteam-land\n")
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value=history))
    monkeypatch.setattr(cl, "out", Mock(return_value=str(tmp_path)))
    monkeypatch.setattr(cl, "install_union_logs", Mock())
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout=leftover, stderr=""))
    monkeypatch.setattr(cl, "git", git)
    if leftover:
        with pytest.raises(SystemExit) as exc:
            cl.cmd_install_hook(team, SimpleNamespace())
        assert "hook.codeteam-land.command /x/guard" in str(exc.value)
    else:
        cl.cmd_install_hook(team, SimpleNamespace())
    out = capsys.readouterr().out
    config = [c for c in git.call_args_list if c.args[1:3] == ("config", "--local")]
    guard = tmp_path / "codeteam-land-guard"
    cl.install_union_logs.assert_called_once()
    if history == "jj":
        assert not legacy.exists()
        assert guard.is_file()
        assert config == [call(team.repo, "config", "--local", "hook.codeteam-land.event", "reference-transaction"),
                          call(team.repo, "config", "--local", "hook.codeteam-land.command", str(guard))]
        assert "installed " in out
    else:
        assert not guard.exists()
        assert config == [call(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.event", check=False),
                          call(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.command", check=False),
                          call(team.repo, "config", "--local", "--get-regexp", r"^hook\.codeteam-land\.", check=False)]
        if not leftover:
            assert out == "history ccwuji: codeteam-land's config hook is not set; Wuji's guard holds the refs\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_install_hook_ccwuji")


SET = "history ccwuji: codeteam-land's config hook is not set; Wuji's guard holds the refs\n"


@pytest.mark.parametrize("wrote, leftover, expected", [
    pytest.param(True, "", SET, id="ccwuji"),
    pytest.param(True, "hook.codeteam-land.command /x/guard\n", None, id="ccwuji-leftover"),
    pytest.param(False, "", "install-hook: already done\n", id="already-done"),
])
def test_install_hook(monkeypatch, tmp_path, capsys, wrote, leftover, expected):
    team = SimpleNamespace(repo=tmp_path, integration="integration", landing="landing",
                           m={"base": "main"}, lab=False, c=lambda name, default: default)
    legacy = tmp_path / "hooks" / "reference-transaction"
    legacy.parent.mkdir()
    legacy.write_text("codeteam-land\n")
    monkeypatch.setattr(cl, "out", Mock(return_value=str(tmp_path)))
    monkeypatch.setattr(cl, "install_union_logs", Mock(return_value=wrote))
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
    assert not guard.exists()
    get = call(team.repo, "config", "--local", "--get-regexp", r"^hook\.codeteam-land\.", check=False)
    assert config == [get,
                      call(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.event", check=False),
                      call(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.command", check=False),
                      get]
    if expected is not None:
        assert out == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

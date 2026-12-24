# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.landing.hook import attributes as cl
from dan.testing.landing_folders import memory

SET = "history ccwuji: codeteam-land's config hook is not set; Wuji's guard holds the refs\n"


@pytest.mark.parametrize(
    "wrote, leftover, expected",
    [
        pytest.param(True, "", SET, id="ccwuji"),
        pytest.param(True, "hook.codeteam-land.command /x/guard\n", None, id="ccwuji-leftover"),
    ],
)
def test_install_hook(monkeypatch, capsys, wrote, leftover, expected):
    ports = memory()
    tmp_path = ports.here.parent
    team = SimpleNamespace(
        repo=tmp_path,
        integration="integration",
        landing="landing",
        m={"base": "main"},
        lab=False,
        c=lambda name, default: default,
    )
    legacy = tmp_path / "hooks" / "reference-transaction"
    ports.files.ensure_folder(legacy.parent)
    ports.files.write_text(legacy, "codeteam-land\n")
    monkeypatch.setattr(cl, "out", Mock(return_value=str(tmp_path)))
    monkeypatch.setattr(cl, "install_union_logs", Mock(return_value=wrote))
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout=leftover, stderr=""))
    monkeypatch.setattr(cl, "git", git)
    if leftover:
        with pytest.raises(SystemExit) as exc:
            cl.cmd_install_hook(ports, team, SimpleNamespace())
        assert "hook.codeteam-land.command /x/guard" in str(exc.value)
    else:
        cl.cmd_install_hook(ports, team, SimpleNamespace())
    out = capsys.readouterr().out
    config = [c for c in git.call_args_list if c.args[2:4] == ("config", "--local")]
    guard = tmp_path / "codeteam-land-guard"
    cl.install_union_logs.assert_called_once()
    assert not ports.files.exists(guard)
    get = call(ports, team.repo, "config", "--local", "--get-regexp", r"^hook\.codeteam-land\.", check=False)
    assert config == [
        get,
        call(ports, team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.event", check=False),
        call(ports, team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.command", check=False),
        get,
    ]
    if expected is not None:
        assert out == expected


@pytest.mark.parametrize("obsolete", ["RULINGS.md", "DECISIONS.md"])
@pytest.mark.parametrize("product", [True, False])
def test_union_policy_leaves_product_attributes_and_replaces_obsolete_entries(obsolete, product):
    ports = memory()
    common = ports.here.parent
    path = common / "info/attributes"
    ports.files.ensure_folder(path.parent)
    ports.files.write_text(path, f"*.png binary\n{cl.UNION_MARK}\n{obsolete} merge=union\n{cl.UNION_END}\n")
    decided = {"CHANGELOG"} if product else set()
    assert cl.install_union_logs(ports, common, decided)
    assert not cl.install_union_logs(ports, common, decided)
    attrs = ports.files.read_text(path)
    assert attrs.startswith("*.png binary\n") and obsolete not in attrs
    assert [line for line in attrs.splitlines() if "merge=union" in line] == (
        [] if product else ["CHANGELOG.md merge=union", "*_CHANGELOG.md merge=union"])


def test_product_changelog_policy_is_read_from_integration(monkeypatch):
    ports = memory()
    team = SimpleNamespace(repo=ports.here.parent, integration="integration", m={})
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout="**/docs/CHANGELOG.md merge=union\n*.png binary\n"))
    monkeypatch.setattr(cl, "git", git)
    assert cl.product_union_families(ports, team) == {"CHANGELOG"}
    git.assert_called_once_with(ports, team.repo, "show", "integration:.gitattributes", check=False)

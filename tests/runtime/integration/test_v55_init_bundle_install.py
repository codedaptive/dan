# One table covers installation, preservation and re-installation through one interface.
import json
import sys

import pytest


@pytest.mark.parametrize("case", ["install", "fold", "guard-off", "source", "no-bundle", "rerun", "kept"])
def test_seed_claude_home_bundle(runtime_codeteam, tmp_path, monkeypatch, pinned_git, capsys, case):
    monkeypatch.setenv("HOME", str(tmp_path))
    tools = tmp_path / "tools"
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", tools)
    repo = tmp_path / "sample-repo"
    repo.mkdir()
    pinned_git(repo, "init", "-q", "-b", "main")
    bundle = tools / "agents-bundle"
    files = {
        "agents/alpha.md": "alpha agent\n",
        "agents/beta.md": "beta agent\n",
        "variants/fold/agents/request-lead-fold.md": "fold agent\n",
        "skills/first/SKILL.md": "first skill\n",
        "skills/second/SKILL.md": "second skill\n",
        "rules/global.md": "global rules\n",
        "rules/product.md": "{{team}} {{repo}} {{base_branch}} {{checkout}} {{zones}}\n",
        "rules/team-layout.md": "{{team}} {{repo}} {{base_branch}} {{checkout}} {{zones}}\n",
        "commands/check.md": "check command\n",
        "hooks/effort-ladders.json": '{"ladder": ["low", "high"]}\n',
        "models.json": '{"models": ["sample"]}\n',
        "mapping.toml": 'name = "fixture"\n',
    }
    if case != "no-bundle":
        for name, content in files.items():
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        (bundle / "hooks/settings.json").write_text(json.dumps({
            "env": {"BUNDLE_ENV": "yes"},
            "hooks": [
                {"event": "SessionStart", "matcher": None, "script": "effort-mode.py", "timeout": 10},
                {"event": "PreToolUse", "matcher": "Bash", "script": "provenance.py", "timeout": 20},
            ],
            "guard_hooks": [
                {"event": "SessionStart", "matcher": None, "script": "zone-guard.py start", "timeout": 15},
            ],
        }))
        (bundle / "manifest.json").write_text(json.dumps({
            "catalog_commit": "0123456789abcdef0123456789abcdef01234567",
            "files": {"agents/alpha.md": ["roles/alpha.md"], "agents/beta.md": ["roles/beta.md"]},
        }))
    extra = {"fold": 'review = "fold"\n', "guard-off": "zone_guard = false\n"}.get(case, "")
    source = tmp_path / "source"
    if case == "source":
        (source / "agents").mkdir(parents=True)
        (source / "agents/x.md").write_text("source agent\n")
        extra = f"claude_source = {json.dumps(str(source))}\n"
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fixture-product"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
        f'worktree_root = {json.dumps(str(tmp_path / "worktrees"))}\n'
        + extra + '[[lanes]]\nname = "runtime"\npath = "."\n'
    )
    team = runtime_codeteam.Team(manifest)
    home = team.home / "claude"
    if case == "kept":
        home.mkdir(parents=True)
        (home / "personal.txt").write_text("keep me\n")

    runtime_codeteam.seed_claude_home(team)
    output = capsys.readouterr().out
    if case == "source":
        assert (home / "agents/x.md").read_text() == "source agent\n"
        assert f"claude home: seeded from {source}" in output
        assert not (home / "catalog.json").exists()
        assert not (home / "agents/alpha.md").exists()
        assert not (home / "models.json").exists()
        return
    if case == "no-bundle":
        assert "no claude_source; claude home starts empty" in output
        assert home.is_dir()
        assert list(home.iterdir()) == []
        return
    if case == "kept":
        assert "claude home: kept" in output
        assert sorted(p.name for p in home.iterdir()) == ["personal.txt"]
        assert (home / "personal.txt").read_text() == "keep me\n"
        return

    assert (home / "catalog.json").is_file()
    if case == "rerun":
        (bundle / "agents/alpha.md").write_text("updated alpha\n")
        (bundle / "skills/second/SKILL.md").unlink()
        (bundle / "skills/second").rmdir()
        (home / "agents/mine.md").write_text("personal agent\n")
        runtime_codeteam.seed_claude_home(team)
        assert (home / "agents/alpha.md").read_text() == "updated alpha\n"
        assert not (home / "skills/second").exists()
        assert (home / "agents/mine.md").read_text() == "personal agent\n"
        assert json.loads((home / "catalog.json").read_text())["files"]["skills"] == ["first"]
    else:
        for name in ("agents/alpha.md", "agents/beta.md", "skills/first/SKILL.md", "skills/second/SKILL.md",
                     "rules/global.md", "commands/check.md", "hooks/effort-ladders.json", "models.json"):
            assert (home / name).read_bytes() == (bundle / name).read_bytes()
        for name in ("mapping.toml", "manifest.json"):
            assert not (home / name).exists()
        for name in ("product.md", "team-layout.md"):
            text = (home / "rules" / name).read_text()
            assert "{{" not in text
            for value in ("fixture-product", "sample-repo", "main", str(repo), "`runtime`"):
                assert value in text
        fold = home / "agents/request-lead-fold.md"
        assert fold.exists() == (case == "fold")
        if case == "fold":
            assert fold.read_text() == "fold agent\n"
        catalog = json.loads((home / "catalog.json").read_text())
        assert catalog["product"] == "fixture-product"
        assert catalog["catalog_commit"] == "0123456789abcdef0123456789abcdef01234567"
        assert isinstance(catalog["installed_at"], str)
        assert catalog["files"] == {
            "agents": (["alpha.md", "beta.md", "request-lead-fold.md"] if case == "fold"
                       else ["alpha.md", "beta.md"]),
            "skills": ["first", "second"],
            "rules": ["global.md", "product.md", "team-layout.md"],
            "commands": ["check.md"], "hooks": ["effort-ladders.json"], ".": ["models.json"],
        }

    settings = json.loads((home / "settings.json").read_text())
    assert settings["env"] == {"BUNDLE_ENV": "yes"}
    command_dir = f"{sys.executable} {tools}/share/claude-hooks"
    expected = {
        "SessionStart": [{"hooks": [{"type": "command", "command": f"{command_dir}/effort-mode.py", "timeout": 10}]}],
        "PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": f"{command_dir}/provenance.py", "timeout": 20}]}],
    }
    if case != "guard-off":
        expected["SessionStart"].append({"hooks": [
            {"type": "command", "command": f"{command_dir}/zone-guard.py start", "timeout": 15}]})
    assert settings["hooks"] == expected

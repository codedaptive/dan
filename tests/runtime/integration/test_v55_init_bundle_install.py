# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def bundle_setup(runtime_session, shared_files, tmp_path):
    ports = runtime_session.ports
    ports.mkdir = lambda path, **kw: shared_files.ensure_folder(path)
    ports.remove_tree = shared_files.remove_tree

    def copy_tree(src, dst, **kwargs):
        for root, dirs, names in shared_files.walk(src):
            target = dst / Path(root).relative_to(src)
            shared_files.ensure_folder(target)
            for name in names:
                shared_files.copy_metadata_and_bytes(Path(root) / name, target / name)

    ports.copy_tree = copy_tree
    bundle = runtime_session.TOOL_DIR / "agents-bundle"
    for name, text in {
        "agents/alpha.md": "alpha agent\n",
        "variants/fold/agents/fold.md": "fold agent\n",
        "rules/product.md": "{{team}} {{repo}} {{base_branch}} {{zones}}\n",
        "hooks/settings.json": '{"env": {"MODE": "team"}}',
        "hooks/effort-ladders.json": '{}\n',
        "models.json": '{"models": ["sample"]}\n',
    }.items():
        path = bundle / name
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, text)
    shared_files.ensure_folder(bundle / "skills")
    team = SimpleNamespace(m={}, home=tmp_path, claude_source=None, product="demo",
                           repo_name="repo", base="main", repo=tmp_path / "repo",
                           lane_specs=[{"name": "runtime"}])
    return team, bundle, tmp_path / "claude"


@pytest.mark.parametrize("case", [
    "memory-plugin", "memory-other", "memory-near-miss", "memory-no-file", "memory-rerun", "fold",
    "settings-archive", "settings-unchanged", "off-record-identical-agent", "off-record-identical-rule",
    "off-record-different", "symlink-agent", "symlink-rule", "models",
])
def test_seed_claude_home_bundle(runtime_session, shared_files, tmp_path, bundle_setup, capsys, case):
    team, bundle, dst = bundle_setup
    files = shared_files
    plugin = tmp_path / ".claude/plugins/installed_plugins.json"
    if case.startswith("memory-"):
        files.ensure_folder(bundle / "skills/memory")
        files.write_text(bundle / "skills/memory/SKILL.md", "memory skill\n")
    if case in ("memory-plugin", "memory-other", "memory-near-miss"):
        files.ensure_folder(plugin.parent)
        key = {"memory-plugin": "mootx01-ce@some-market", "memory-other": "codex@openai-codex",
               "memory-near-miss": "mootx01-ce-old@some-market"}[case]
        files.write_text(plugin, json.dumps({"plugins": {key: [{}]}}))
    if case == "fold":
        team.m["review"] = "fold"

    runtime_session.seed_claude_home(team)
    catalog = dst / "catalog.json"
    if case == "memory-rerun":
        initially_installed = files.exists(dst / "skills/memory/SKILL.md")
        initially_recorded = "memory" in json.loads(files.read_text(catalog))["files"]["skills"]
        files.ensure_folder(plugin.parent)
        files.write_text(plugin, json.dumps({"plugins": {"mootx01-ce@some-market": [{}]}}))
        runtime_session.seed_claude_home(team)
        assert not initially_installed and not initially_recorded

    if case.startswith("memory-"):
        installed = case in ("memory-plugin", "memory-rerun")
        assert files.exists(dst / "skills/memory/SKILL.md") == installed
        assert ("memory" in json.loads(files.read_text(catalog))["files"]["skills"]) == installed
        if installed:
            assert files.read_text(dst / "skills/memory/SKILL.md") == "memory skill\n"
    elif case == "fold":
        assert not files.exists(dst / "agents/fold.md")
        assert "fold.md" not in json.loads(files.read_text(catalog))["files"]["agents"]
    elif case == "models":
        assert not files.exists(dst / "models.json")
        assert "." not in json.loads(files.read_text(catalog))["files"]
    elif case.startswith("settings-"):
        settings = dst / "settings.json"
        if case == "settings-archive":
            files.write_text(settings, '{ "personal": true, "hooks": {} }\n')
        before = files.read_bytes(settings)
        mtime = files.info(settings).mtime_ns
        files.clock.sleep(2)
        runtime_session.seed_claude_home(team)
        archives = files.glob(team.home / "claude-archive", "settings.json.before-hooks-*")
        if case == "settings-archive":
            assert any(files.read_bytes(path) == before for path in archives)
            assert json.loads(files.read_text(settings))["env"] == {"MODE": "team"}
        else:
            assert files.read_bytes(settings) == before
            assert files.info(settings).mtime_ns == mtime
            assert archives == []
    elif case.startswith("off-record-"):
        folder, name, content = ("rules", "product.md", "demo repo main `runtime`\n") if case == "off-record-identical-rule" else (
            "agents", "alpha.md", "alpha agent\n")
        record = json.loads(files.read_text(catalog))
        record["files"][folder].remove(name)
        files.write_text(catalog, json.dumps(record))
        if case == "off-record-different":
            content = "personal agent\n"
            files.write_text(dst / folder / name, content)
        mtime = files.info(dst / folder / name).mtime_ns
        files.clock.sleep(2)
        capsys.readouterr()
        runtime_session.seed_claude_home(team)
        warnings = capsys.readouterr().out
        recorded = json.loads(files.read_text(catalog))["files"][folder]
        assert files.read_text(dst / folder / name) == content
        assert files.info(dst / folder / name).mtime_ns == mtime
        assert name not in recorded
        assert "not on the record" in warnings and name in warnings
    elif case.startswith("symlink-"):
        name, content = ("agents/alpha.md", "alpha agent\n") if case == "symlink-agent" else (
            "rules/product.md", "demo repo main `runtime`\n")
        path = dst / name
        outside = tmp_path / "outside.md"
        files.write_text(outside, "outside unchanged\n")
        files.remove(path)
        files.symlink(path, outside)
        runtime_session.seed_claude_home(team)
        assert not files.is_link(path)
        assert files.info(path).is_file
        assert files.read_text(path) == content
        assert files.read_text(outside) == "outside unchanged\n"

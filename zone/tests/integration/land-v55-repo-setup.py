"""Git repositories and manifests for G7 folder and tool-check base tests."""
import importlib
import json
import os
from pathlib import Path
import shutil

setup = importlib.import_module("land-v55-setup")
git_out = setup.git_out
environment = setup.environment


def g7_check_folders_repo(tmp_path, zones, slot):
    """A small git repo and manifest for G7 folder selection, with real package and check configuration."""
    repo = tmp_path / "repo"
    repo.mkdir()
    for folder in {path for paths in zones.values() for path in paths}:
        package = repo / folder
        (package / "src").mkdir(parents=True)
        (package / "Cargo.toml").write_text(f'[package]\nname = "{package.name}"\nversion = "0.1.0"\n')
        (package / "src" / "x.rs").write_text("pub fn x() {}\n")
    (repo / "Makefile").write_text("check:\n\t@true\n")
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "add", ".")
    git_out(repo, "commit", "-qm", "initial")
    manifest = tmp_path / "team manifest.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\norchestrator = "Orchestrator"\n'
                        f'[env]\nZONE_CHECK_CMD = {json.dumps(slot)}\n'
                        + ''.join(f'[[lanes]]\nname = {json.dumps(zone)}\npath = "."\n'
                                  f'owns = {json.dumps(paths)}\n' for zone, paths in zones.items()))
    return repo, manifest


def tool_check_base_repo(tmp_path, version, old_finding, custom_rules, zone_folder=False):
    """A request or zone worktree with a quality rule, a finding, and an isolated cctao environment."""
    repo = tmp_path / "repo"
    repo.mkdir()
    tools = repo / "tools"
    tools.mkdir()
    rules = tools / "quality.toml" if custom_rules else repo / "tao.toml"
    rules.write_text('version = 1\nowner = "test"\n[[rule]]\nid = "unused-import"\n'
                     'engine = "ruff"\ncheck = "F401"\npaths = ["**/*.py"]\nfix = "Remove import."\n')
    source = tools / "a.py"
    source.write_text("import os\n" if old_finding and version == "v54" else "VALUE = 1\n")
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "add", ".")
    git_out(repo, "commit", "-qm", "initial")
    git_out(repo, "branch", "integration")
    if zone_folder:
        git_out(repo, "checkout", "-qb", "zone-seed")
        source.write_text("VALUE = 1\nimport os\n")
        git_out(repo, "commit", "-qam", "joined finding")
        git_out(repo, "branch", "-f", "integration", "HEAD")
    if old_finding and version == "v55":
        source.write_text("import os\n")
        git_out(repo, "commit", "-qam", "zone boundary")
    base = git_out(repo, "rev-parse", "HEAD")
    tree = tmp_path / "request"
    git_out(repo, "worktree", "add", "-qb", "request", str(tree), base)
    source = tree / "tools" / "a.py"
    source.write_text(source.read_text() + ("VALUE = 1\n" if old_finding else "import os\n"))
    git_out(tree, "commit", "-qam", "request change")
    team_root = tmp_path / "team"
    records = team_root / "land" / "wo"
    records.mkdir(parents=True)
    if version == "v55":
        (records / "request.json").write_text(json.dumps({"wo": "request", "tree": str(tree), "zone_boundary": base}))
    if zone_folder:
        tree = tmp_path / "zone"
        git_out(repo, "worktree", "add", "-qb", "zone", str(tree), base)
        (tree / "later.txt").write_text("later clean change\n")
        git_out(tree, "add", "later.txt")
        git_out(tree, "commit", "-qm", "later clean change")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(team_root))}\n'
                        f'[land]\nv55 = {str(version == "v55").lower()}\n'
                        + ('check_rules = "tools/quality.toml"\n' if custom_rules else ""))
    home = tmp_path / "home"
    home.mkdir()
    env = environment(home)
    cctao = shutil.which("cctao") or str(Path.home() / ".local" / "bin" / "cctao")
    env["PATH"] = str(Path(cctao).parent) + os.pathsep + env.get("PATH", os.defpath)
    return tree, manifest, env

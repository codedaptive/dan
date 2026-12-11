import json
import os


def team_env(tmp_path, session, team="team-product", jin=True):
    home = tmp_path / "home"
    root = home / "devlop" / team
    repo = root / "workcrews/cli/repo-cli"
    (repo / "crates/cli").mkdir(parents=True)
    (repo / "crates/cli/package.json").write_text("{}")
    (repo / ".git").mkdir()
    (root / "team").mkdir()
    (root / "team/team.json").write_text(json.dumps({"lanes": {"cli": {"path": "crates/cli"}}}))
    manifest = root / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n"
                        f"[land]\nroot_files = {json.dumps(['jin.toml'] if jin else [])}\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest)})
    if session != "none":
        env["CODETEAM_SESSION"] = "cli" if session == "lane" else "Kong-X"
    if session == "lane":
        env.update({"CODETEAM_ZONE": "crates/cli", "CODETEAM_SWT": str(repo)})
    return repo, env

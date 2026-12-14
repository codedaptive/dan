"""Disposable checkout and tool paths for the program contracts."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]

# Start with an empty PATH. In particular, watchdog cannot query the host disk or manage snapshots.
TOOLS = {
    "codeteam-statusline": ("cat", "dirname", "grep", "jq", "python3"),
    "capture-metrics.sh": ("cat", "python3"),
    "gate-push.sh": ("mkdir", "date", "cat", "jq"),
}


def prepare_team(home, repo, env, args):
    def git(*words):
        return subprocess.check_output(["git", *words], cwd=repo, env=env, text=True).strip()

    git("init", "-q", "-b", "main")
    # Empty tree refs let ls-tree and migration's history queries run without creating commits.
    if "layers --ref" in args:
        refs = ["refs/tags/empty"]
    elif args.startswith("init "):
        refs = ["refs/remotes/main"]
    elif args.endswith("migrate plan"):
        refs = ["refs/tags/exchange", "refs/tags/integration", "refs/tags/main"]
    else:
        refs = []
    if refs:
        tree = git("write-tree")
        for ref in refs:
            git("update-ref", ref, tree)
    if args.startswith(("branch-audit", "patrol")):
        git("remote", "add", "origin", ".")
    (repo / "w0.toml").write_text(
        f'product = "sample"\nrepo = "{repo}"\nworktree_root = "{home}"\n'
        'base = "main"\nlocal_only = true\n[land]\nenabled = true\n'
        '[v2]\nherdr_session = "dan-w0-test"\n')
    (home / "team").mkdir()
    (home / "team/team.json").write_text('{"product":"sample","lanes":{}}')
    (home / "land").mkdir()
    (home / "land/landed.log").touch()


def entry_environment(home, repo, entry, args):
    tools = home / "tools"
    tools.mkdir()
    env = {
        "HOME": str(home), "TMPDIR": str(home), "CODETEAM_HOME": str(home),
        "PATH": str(tools), "CODETEAM_MANIFEST": "", "GIT_DEFAULT_HASH": "sha1",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file", "COLUMNS": "80",
        "PYTHON_COLORS": "0", "CODETEAM_QUEUE_DIR": str(home / "queue"),
        "CODETEAM_HERDR_BIN": "/usr/bin/false", "CODETEAM_CODEGRAPH": "/usr/bin/false",
    }
    for tool in TOOLS.get(Path(entry).name, ()):
        (tools / tool).symlink_to(sys.executable if tool == "python3" else shutil.which(tool))
    if "w0.toml" in args or (entry == "bin/zone-tool" and args != "--help"):
        (tools / "git").symlink_to(shutil.which("git"))
        prepare_team(home, repo, env, args)
    if entry.endswith("/zone-guard.py") and args != "--help":
        tree = home / "team-sample" / "workcrews" / "sample" / "repo"
        tree.mkdir(parents=True)
        env.update(CODETEAM_SESSION="sample", CODETEAM_ZONE="sample", CODETEAM_SWT=str(tree))
    if args == "questions.md":
        (repo / args).write_text("- q1 | First?\n- unformatted\n")
    if args == "--registry sessions.json status":
        (repo / "sessions.json").write_text('{"sessions":{"sample":{"state":"idle","pid":123}}}')
    return env


def entry_path(home, entry):
    # These ignore argv and resolve state relative to the entry or buildq/repo_root.py.
    # Give both an empty checkout, with only their code and no teams, sessions or job state.
    if entry not in ("bin/codeteam-watchdog", "bin/codeteam-continue"):
        return ROOT / entry
    checkout = home / "tool"
    (checkout / "bin").mkdir(parents=True)
    shutil.copyfile(ROOT / entry, checkout / entry)
    (checkout / "share").symlink_to(ROOT / "share")
    if entry.endswith("-watchdog"):
        shutil.copytree(ROOT / "bin/buildq", checkout / "bin/buildq",
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
    else:
        (checkout / "bin/land_v55").symlink_to(ROOT / "bin/land_v55")
        (checkout / "v2").symlink_to(ROOT / "v2")
    return checkout / entry

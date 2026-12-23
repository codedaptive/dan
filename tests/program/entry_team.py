"""Disposable checkout and tool paths for the program contracts."""
from pathlib import Path
import shutil

from dan.testing.program_tools import tool_environment

ROOT = Path(__file__).resolve().parents[2]


def prepare_team(home, repo, args):
    refs = repo / ".git/refs"
    refs.mkdir(parents=True)
    if "layers --ref" in args:
        names = ("empty",)
    elif args.startswith("init "):
        names = ("main",)
    elif args.endswith("migrate plan"):
        names = ("exchange", "integration", "main")
    else:
        names = ()
    for name in names:
        (refs / name).touch()
    (repo / "w0.toml").write_text(
        f'product = "sample"\nrepo = "{repo}"\nworktree_root = "{home}"\n'
        'base = "main"\nlocal_only = true\n[land]\nenabled = true\n'
        '[v2]\nherdr_session = "dan-w0-test"\n')
    (home / "team").mkdir()
    (home / "team/team.json").write_text('{"product":"sample","lanes":{}}')
    (home / "land").mkdir()
    (home / "land/landed.log").touch()


def entry_environment(home, repo, entry, args):
    tools = tool_environment(home, history=Path(entry).name in {"codeteam-land", "zone-tool", "codeteam"},
                             plugin=args in {"plugin questions", "plugin tail"})
    env = {
        "HOME": str(home), "TMPDIR": str(home), "CODETEAM_HOME": str(home),
        **tools, "CODETEAM_MANIFEST": "", "GIT_DEFAULT_HASH": "sha1",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file", "COLUMNS": "80",
        "PYTHON_COLORS": "0", "CODETEAM_QUEUE_DIR": str(home / "queue"),
    }
    if "w0.toml" in args or (entry == "bin/zone-tool" and args != "--help"):
        prepare_team(home, repo, args)
    if entry.endswith("/zone-guard.py") and args != "--help":
        tree = home / "team-sample" / "workcrews" / "sample" / "repo"
        tree.mkdir(parents=True)
        env.update(CODETEAM_SESSION="sample", CODETEAM_ZONE="sample", CODETEAM_SWT=str(tree))
    if args == "team":
        (repo / "team").mkdir()
        (repo / "team/questions.md").write_text("- q1 | First?\n- unformatted\n")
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
        (checkout / "v2").symlink_to(ROOT / "v2")
    return checkout / entry

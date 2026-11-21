#!/opt/homebrew/bin/python3 -u
"""A repo that tracks its own .claude/skills (codegraph's fork) still gets the team's skills, linked by name and kept
out of git (2026-11-09). A throwaway repo."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path(__file__).resolve().parents[3]
LAND = str(HOME / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="team-skills-"))
os.environ["SSH_AUTH_SOCK"] = str(W / "unused-ssh-auth-sock")
os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
REPO, ROOT = W / "repo", W / "team"
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


def sh(cmd, cwd=REPO):
    try:
        return subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        print(f"  FAIL timed out waiting for command: {cmd}")
        sys.exit(1)


(REPO / ".claude" / "skills" / "up1").mkdir(parents=True)
(REPO / ".claude" / "skills" / "up1" / "SKILL.md").write_text("upstream\n")
(REPO / "A").mkdir()
(REPO / "A" / "x").write_text("1\n")
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm i && git branch integration")
skills = ROOT / "team" / "claude" / "skills"
for n in ("up1", "refocus", "zone-tests"):
    (skills / n).mkdir(parents=True)
    (skills / n / "SKILL.md").write_text(n + "\n")
(W / "team.toml").write_text(f'repo = "{REPO}"\nintegration = "integration"\nworktree_root = "{ROOT}"\n'
                             '[[lanes]]\nname = "A"\npath = "A"\n[land]\ncheck = ""\ngates = ""\nnotify = "true"\nseed_index = false\n')
e = {k: v for k, v in os.environ.items() if not k.startswith("CODETEAM_")}
try:
    tree = Path(subprocess.run([LAND, str(W / "team.toml"), "wo-cut", "A", "w1"], capture_output=True, text=True,
                               env=e, timeout=120).stdout.strip())
except subprocess.TimeoutExpired as exc:
    print(f"  FAIL timed out waiting for command: {exc.cmd}")
    sys.exit(1)
d = tree / ".claude" / "skills"
print("== a work order tree")
t("each team skill is linked in by name", (d / "refocus").is_symlink() and (d / "zone-tests").is_symlink())
t("the repo's own skill of the same name is left alone", (d / "up1").is_dir() and not (d / "up1").is_symlink())
t("git sees nothing new", sh("git status --porcelain", cwd=tree).stdout == "", sh("git status --porcelain", cwd=tree).stdout)
t("git add -A stages nothing", sh("git add -A --dry-run", cwd=tree).stdout == "")

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)

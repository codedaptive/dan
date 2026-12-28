"""The files of the landing exercise's isolated team: the repo's first tree and the manifest."""
import json
from pathlib import Path


def write_team(root: Path, repo: Path, zones: tuple[str, ...], makefile: str) -> None:
    for zone in zones:
        (repo / zone / "tests/integration").mkdir(parents=True)
        (repo / zone / "file").write_text("base\n")
        (repo / zone / "tests/integration" / f"test_{zone}.py").write_text(f"def test_{zone}():\n    assert True\n")
    (repo / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (repo / "Makefile").write_text(makefile.replace("@ROOT@", str(root)))
    notify = f"echo {{kind}} {{to}} {{text}} >> {root / 'notify.log'}"
    lanes = "".join(f'[[lanes]]\nname = "{zone}"\npath = "."\nowns = ["{zone}"]\n' for zone in zones)
    (root / "team.toml").write_text(
        f"repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root))}\n"
        f'base = "main"\n[land]\nenabled = true\njin = 0\n'
        f"zone_remote = {json.dumps(str(root / 'zone-remote.git'))}\n"
        f'check_command = ["make", "-s", "land-check"]\nroot_files = ["Makefile", ".gitignore"]\n'
        f"notify = {json.dumps(notify)}\n{lanes}")

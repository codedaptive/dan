# codechi:test zit
import json
import os
from pathlib import Path
import subprocess
import sys


def test_team_hook_isolated(tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "fixture"\nworktree_root = {json.dumps(str(tmp_path / "base"))}\n')
    team_dir = tmp_path / "base" / "team"
    team_dir.mkdir(parents=True)
    (team_dir / "team.json").write_text('{"lanes": {"alpha": {"path": "pkg/alpha"}}}')
    before = {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in [tmp_path, *tmp_path.rglob("*")]}
    script = '''\
import json
import sys
from dan.adapters.files import LocalFiles
from dan.team.team_hook import team_hook

session = team_hook(LocalFiles(), sys.argv[1]).session("alpha")
prefixes = ("dan.runtime", "dan.program.session", "codeteam2.program", "v2.codeteam2.program")
v1 = sorted(name for name in sys.modules if any(name == p or name.startswith(p + ".") for p in prefixes))
print(json.dumps({"key": session.key, "v1": v1, "team_imported": "dan.team.team" in sys.modules}))
'''
    result = subprocess.run(
        [sys.executable, "-c", script, str(manifest)],
        cwd=tmp_path,
        env={**os.environ, "HOME": str(tmp_path), "PYTHONPATH": str(Path(__file__).parents[3] / "lib")},
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout) == {"key": "alpha", "v1": [], "team_imported": False}
    assert {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in [tmp_path, *tmp_path.rglob("*")]} == before

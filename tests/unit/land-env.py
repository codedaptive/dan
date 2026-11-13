#!/opt/homebrew/bin/python3 -u
"""The gate's environment expands {root} and {home} in a team's [env], as v1 does for sessions (2026-11-08).
Moved from tests/integration by rule 11 (Orc-Codeteam-jj #4163, D416): one function, a manifest in a temp folder."""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

HOME = Path(__file__).resolve().parents[2]
ld = importlib.machinery.SourceFileLoader("cl", str(HOME / "bin" / "codeteam-land"))
sp = importlib.util.spec_from_loader("cl", ld)
cl = importlib.util.module_from_spec(sp)
with patch("subprocess.run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    ld.exec_module(cl)

W = Path(tempfile.mkdtemp(prefix="land-env-"))
(W / "repo").mkdir()
(W / "team.toml").write_text(f'repo = "{W / "repo"}"\nworktree_root = "{W / "root"}"\n'
                             '[env]\nA = "{root}/moot/current"\nB = "{home}/x"\nC = "~/y"\n')
env = cl.team_env(cl.Team(str(W / "team.toml"), create=True))
root = cl.Team(str(W / "team.toml")).root
ok = env["A"] == f"{root}/moot/current" and env["B"] == f"{root}/team/x" and env["C"] == str(Path.home() / "y")
print(("  PASS" if ok else "  FAIL") + " {root}, {home} and ~ are expanded", "" if ok else (env["A"], env["B"], env["C"]))
sys.exit(0 if ok else 1)

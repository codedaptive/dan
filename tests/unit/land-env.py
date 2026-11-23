#!/opt/homebrew/bin/python3 -u
"""The gate's environment expands {root} and {home} in a team's [env], as v1 does for sessions (2026-11-08).
Moved from tests/integration by rule 11 (Orc-Codeteam-jj #4163, D416): one function, a manifest in a temp folder.
Isolated (Orc-Codeteam-jj #4193, D426): the team names its own TMPDIR, so team_env makes no folder and runs no
tmutil; HOME is a temp folder; a command run while the case runs fails it.
Every step environment's PATH includes the user's local bin directory."""
import importlib
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

W = Path(tempfile.mkdtemp(prefix="land-env-"))
# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(W / "queue")

ROOT = Path(__file__).resolve().parents[2]
cl = setup.load_entry("cl", run={"stdout": "", "stderr": "", "returncode": 0})


def ran(*args, **kwargs):
    raise AssertionError(f"team_env ran a command: {args[0] if args else kwargs}")


def case():
    (W / "repo").mkdir()
    (W / "team.toml").write_text(f'repo = "{W / "repo"}"\nworktree_root = "{W / "root"}"\n'
                                 f'[env]\nTMPDIR = "{W / "tmp"}/"\n'
                                 'A = "{root}/moot/current"\nB = "{home}/x"\nC = "~/y"\n')
    with (patch.dict(os.environ, {"HOME": str(W / "home")}),
          patch("subprocess.run", side_effect=ran), patch("subprocess.Popen", side_effect=ran)):
        team = cl.Team(str(W / "team.toml"), create=False)
        env = cl.team_env(team)
    want = {"A": f"{team.root}/moot/current", "B": f"{team.root}/team/x", "C": f"{W / 'home'}/y"}
    got = {k: env[k] for k in want}
    return got == want and not (W / "root").exists(), got


def test_step_env_path():
    home = W / "home"
    home.mkdir(exist_ok=True)
    (W / "repo").mkdir(exist_ok=True)
    (W / "path.toml").write_text(
        f'repo = "{W / "repo"}"\nworktree_root = "{W / "root"}"\n'
        f'[env]\nTMPDIR = "{W / "tmp"}/"\n')
    cases = [("local_bin_added", "/x/bin:/usr/bin",
              [str(ROOT / "bin"), str(ROOT / "v2" / "bin"), str(home / ".cargo" / "bin"),
               "/opt/homebrew/bin", str(home / ".local" / "bin"), "/x/bin", "/usr/bin", "/bin"])]
    failed = []
    for name, inherited, expected in cases:
        try:
            with patch.dict(os.environ, {"PATH": inherited, "HOME": str(home)}):
                fresh = setup.load_entry("cl_step_path", run={"stdout": "", "stderr": "", "returncode": 0})
                with (patch("subprocess.run", side_effect=ran), patch("subprocess.Popen", side_effect=ran)):
                    team = fresh.Team(str(W / "path.toml"), create=False)
                    got = fresh.team_env(team)["PATH"].split(":")
                assert got == expected, f"got {got!r}, expected {expected!r}"
        except (Exception, SystemExit) as exc:
            failed.append(name)
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {name}")
    return not failed


def test_landing_disables_incremental_for_every_group():
    (W / "repo").mkdir(exist_ok=True)
    (W / "incremental.toml").write_text(
        f'repo = "{W / "repo"}"\nworktree_root = "{W / "root"}"\n'
        f'[env]\nTMPDIR = "{W / "tmp"}/"\nCARGO_INCREMENTAL = "1"\n')
    original = {k: v for k, v in os.environ.items() if k != "CARGO_INCREMENTAL"}
    with (patch.dict(os.environ, original, clear=True),
          patch("subprocess.run", side_effect=ran), patch("subprocess.Popen", side_effect=ran)):
        team = cl.Team(str(W / "incremental.toml"), create=False)
        envs = {group: cl.team_env(team, group) for group in ("unit", "integration", "validation", None)}
        assert team.m["env"]["CARGO_INCREMENTAL"] == "1"
        assert dict(os.environ) == original
        assert not (W / "root").exists()
        assert {group: env["CARGO_INCREMENTAL"] for group, env in envs.items()} == {
            "unit": "0", "integration": "0", "validation": "0", None: "0"}


if sys.argv[1:] == ["incremental"]:
    try:
        test_landing_disables_incremental_for_every_group()
    finally:
        shutil.rmtree(W, ignore_errors=True)
else:
    ok, got = case()
    print(("  PASS" if ok else "  FAIL") + " {root}, {home} and ~ are expanded", "" if ok else got)
    path_ok = test_step_env_path()
    if ok:
        try:
            test_landing_disables_incremental_for_every_group()
        finally:
            shutil.rmtree(W, ignore_errors=True)
    else:
        print(f"  ({W} kept for a look)")
    sys.exit(0 if ok and path_ok else 1)

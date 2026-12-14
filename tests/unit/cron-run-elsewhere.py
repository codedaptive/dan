#!/opt/homebrew/bin/python3 -u
"""A team another checkout's tools run is left alone by this checkout's cron jobs (D458, Orc-Codeteam-jj #4273):
mortar's launchd land job runs codeteam-jj's codeteam-land on codeteam-jj's teams/mortar.toml, so production's stale
teams/mortar.toml must not drive an hourly v1 sweep, rotate, tick or patrol, or a minute wake, on mortar. The rule is
the watchdog's runs_from (D413): the land job names another checkout's tool and another manifest. Temp folders only."""
import contextlib
import importlib.machinery
import importlib.util
import io
import plistlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
from dan.model.jobs import PREFIX as LABEL_PREFIX, OLD_PREFIX as OLD_LABEL_PREFIX

def load():
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("codeteam_run_elsewhere", str(ROOT / "bin" / "codeteam"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


ct = load()

def manifest(folder, name="mortar"):
    folder.mkdir(parents=True, exist_ok=True)
    m = folder / f"{name}.toml"
    m.write_text(f'product = "{name}"\nrepo = "{folder / "repo"}"\nbase = "main"\nworktree_root = "{folder / "team"}"\n')
    return m

def land_job(agents, name, land, manifest_path, prefix):
    agents.mkdir(parents=True, exist_ok=True)
    with open(agents / f"{prefix}.codeteam-land.{name}.plist", "wb") as f:
        plistlib.dump({"Label": f"{prefix}.codeteam-land.{name}",
                       "ProgramArguments": ["/opt/homebrew/bin/python3", str(land), str(manifest_path), "run"]}, f)

def setup(d):
    """This checkout's teams/ with a copy of mortar's manifest; another checkout holding the manifest of record."""
    teams, agents, other = d / "teams", d / "LaunchAgents", d / "codeteam-jj"
    copy = manifest(teams)
    record = manifest(other / "teams")
    return teams, agents, other, copy, record


LAND_JOB_CASES = (
    ("old_only", None, "other", True),
    ("new_only", "other", None, True),
    ("new_wins", "local", "other", False),
    ("unreadable_new", "unreadable", "other", True),
)

def test_land_job_prefixes(case):
    name, new, old, returns_record = case
    with tempfile.TemporaryDirectory() as d:
        teams, agents, other, copy, record = setup(Path(d))
        for prefix, job in ((LABEL_PREFIX, new), (OLD_LABEL_PREFIX, old)):
            if job == "unreadable":
                agents.mkdir(parents=True, exist_ok=True)
                (agents / f"{prefix}.codeteam-land.mortar.plist").write_text("not a plist")
            elif job:
                land_job(agents, "mortar", (ct.TOOL_DIR if job == "local" else other) / "bin" / "codeteam-land",
                         record, prefix)
        expected = str(record) if returns_record else None
        actual = ct.run_elsewhere(ct.Team(str(copy)), agents=agents, teams=teams)
        assert actual == expected, f"{name}: expected {expected!r}, got {actual!r}"

def test_a_team_this_checkouts_land_tool_runs_is_this_checkouts():
    with tempfile.TemporaryDirectory() as d:
        teams, agents, other, copy, record = setup(Path(d))
        land_job(agents, "mortar", ct.TOOL_DIR / "bin" / "codeteam-land", record, OLD_LABEL_PREFIX)
        assert ct.run_elsewhere(ct.Team(str(copy)), agents=agents, teams=teams) is None

def test_the_manifest_the_land_job_names_is_its_own_record():
    """codeteam-jj's own checkout running its own teams/mortar.toml: the job names that very manifest."""
    with tempfile.TemporaryDirectory() as d:
        teams, agents, other, copy, record = setup(Path(d))
        land_job(agents, "mortar", other / "bin" / "codeteam-land", copy, OLD_LABEL_PREFIX)
        assert ct.run_elsewhere(ct.Team(str(copy)), agents=agents, teams=teams) is None

def test_a_manifest_outside_this_checkouts_teams_is_never_a_copy():
    """Test teams and other clones' manifests: the cron loop covers teams/*.toml only."""
    with tempfile.TemporaryDirectory() as d:
        teams, agents, other, copy, record = setup(Path(d))
        land_job(agents, "mortar", other / "bin" / "codeteam-land", record, OLD_LABEL_PREFIX)
        elsewhere = manifest(Path(d) / "scratch")
        assert ct.run_elsewhere(ct.Team(str(elsewhere)), agents=agents, teams=teams) is None

def test_no_land_job_or_an_unreadable_one_is_this_checkouts():
    with tempfile.TemporaryDirectory() as d:
        teams, agents, other, copy, record = setup(Path(d))
        assert ct.run_elsewhere(ct.Team(str(copy)), agents=agents, teams=teams) is None
        agents.mkdir(parents=True, exist_ok=True)
        (agents / f"{OLD_LABEL_PREFIX}.codeteam-land.mortar.plist").write_text("not a plist")
        assert ct.run_elsewhere(ct.Team(str(copy)), agents=agents, teams=teams) is None

def dispatch(cmd, copy, record):
    """main() for `codeteam <cmd> <copy>`, with run_elsewhere answering the record and every job refusing to run."""
    calls = []
    saved = {name: getattr(ct, name) for name in ("run_elsewhere", "cmd_sweep", "cmd_wake", "cmd_rotate")}
    ct.run_elsewhere = lambda t: str(record)
    for name in ("cmd_sweep", "cmd_wake", "cmd_rotate"):
        setattr(ct, name, lambda t, a, name=name: calls.append(name))
    argv, sys.argv = sys.argv, ["codeteam", cmd, str(copy)]
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            ct.main()
    finally:
        sys.argv = argv
        for name, value in saved.items():
            setattr(ct, name, value)
    return calls, out.getvalue()

def test_cron_jobs_stand_aside_and_say_so_except_the_minute_wake():
    with tempfile.TemporaryDirectory() as d:
        teams, agents, other, copy, record = setup(Path(d))
        calls, out = dispatch("sweep", copy, record)
        assert calls == [] and "stands aside (D458)" in out and str(record) in out, (calls, out)
        calls, out = dispatch("rotate", copy, record)
        assert calls == [] and "stands aside" in out, (calls, out)
        calls, out = dispatch("wake", copy, record)
        assert calls == [] and out == "", (calls, out)

def main():
    tests = [(k, v) for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v) and v is not test_land_job_prefixes]
    tests += [(f"test_land_job_prefixes[{case[0]}]", lambda case=case: test_land_job_prefixes(case))
              for case in LAND_JOB_CASES]
    failed = 0
    for name, test in tests:
        try:
            test()
            print(f"  PASS {name}")
        except Exception as e:                 # noqa: BLE001 - a test's failure of any kind is reported
            failed += 1
            print(f"  FAIL {name}: {e!r}")
    print("all passed" if not failed else f"{failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

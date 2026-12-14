"""run_smoke: one smoke run, the steps of v2/smoke/run.py's docstring, for its parsed arguments."""
import shutil
import sqlite3
import subprocess
import sys
import time

from dan.manifest import reader

from .constants import CT, ENV, SANDBOX, V2
from .files import FILES
from .manifest import manifest
from .sh import sh

TASK = ("Smoke task 1. The specs in docs/reference are ahead of the code. Get the code to match them, through the "
        "zone lanes: alpha implements ALPHA_SPEC items 2 and 3 with tests; beta implements BETA_SPEC items 2 and 3 "
        "with tests. beta's item 3 needs alpha's median, so alpha's work lands first. Each lane pushes its work up "
        "when its zone tests pass. Report DONE to Bob, with the commits on main, when both have landed.")


def run_smoke(a):
    name = a.name.lower()
    if name in ("smoke", "fulcrumcopy") or not name.isalnum():
        raise SystemExit("pick another --name (letters and digits; not an existing team)")
    project, origin, root = SANDBOX / f"{name}-project", SANDBOX / f"{name}-origin.git", SANDBOX / f"team-{name}"
    mpath = V2 / "teams" / f"{name}.toml"
    c2 = str(V2 / "bin" / "codeteam2")
    t0 = time.time()

    # 0. A previous run of this name: take it down and remove it (sandbox paths only).
    if mpath.exists():
        subprocess.run([c2, "down", str(mpath), "--close"], env=ENV, capture_output=True)
        time.sleep(3)
    for p in (project, origin, root):
        if p.exists():
            assert str(p).startswith(str(SANDBOX) + "/"), p
            shutil.rmtree(p)

    # 1. The project.
    sh("git", "init", "-q", "--bare", "-b", "main", str(origin))
    project.mkdir(parents=True)
    sh("git", "init", "-q", "-b", "main", cwd=project)
    for rel, body in FILES.items():
        f = project / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body)
    sh("git", "add", "-A", cwd=project)
    sh("git", "-c", "user.email=smoke@local", "-c", "user.name=smoke", "commit", "-qm", "smoke project", cwd=project)
    sh("git", "remote", "add", "origin", str(origin), cwd=project)
    sh("git", "push", "-q", "origin", "main", cwd=project)
    base_commit = sh("git", "rev-parse", "HEAD", cwd=project).strip()
    mpath.write_text(manifest(name, project, root, a.factory, a.herdr_session))

    sh(str(CT / "bin" / "codeteam"), "init", str(mpath), "--all-lanes")
    print(sh(c2, "up", str(mpath)).strip().splitlines()[-1])
    db = root / "team" / "v2" / "messages.db"

    sys.path.insert(0, str(V2))
    from dan.manifest.seats import loop_seat_name as seat_name
    team = reader.loads(mpath.read_text())
    orc = seat_name(team, "orchestrator")
    task = TASK + (" This team runs the full flow: lanes push up to exchange, "
                   f"{seat_name(team, 'reviewer')} reviews each feature, you integrate exchange with READY from every "
                   f"decider, and {seat_name(team, 'lander')} promotes integration to main. Report DONE "
                   "to Bob only once the work is on main." if a.factory else "")
    sh(c2, "say", str(mpath), "general", "Bob", "REQUEST", orc, task)
    print(f"task sent; waiting up to {a.timeout}s for the orchestrator's report to Bob ...", flush=True)
    done = None
    while time.time() - t0 < a.timeout:
        time.sleep(10)
        con = sqlite3.connect(str(db))
        row = con.execute("SELECT id, kind, body FROM messages WHERE target='user' AND kind IN ('DONE','ANSWER') "
                          "AND sender = ? ORDER BY id DESC LIMIT 1", (orc,)).fetchone()
        con.close()
        if row:
            done = row
            break

    # 4. Checks.
    checks = []
    checks.append(("the orchestrator reported to Bob", bool(done), f"#{done[0]} {done[1]}: {done[2][:160]}" if done else "no report"))
    tests = subprocess.run(["make", "test"], cwd=project, env=ENV, capture_output=True, text=True)
    out = (tests.stdout + tests.stderr).strip().splitlines()
    checks.append(("the full suite passes on main", tests.returncode == 0, out[-3:] if out else []))
    log = sh("git", "log", "--oneline", f"{base_commit}..main", cwd=project).strip().splitlines()
    checks.append(("main has the work", len(log) >= (1 if a.factory else 2), log))   # a promote squashes into one
    con = sqlite3.connect(str(db))
    left = con.execute("SELECT COUNT(*) FROM messages WHERE state IN ('queued','held')").fetchone()[0]
    total = con.execute("SELECT COUNT(*) FROM messages WHERE kind != 'RUNTIME'").fetchone()[0]
    con.close()
    info = f"{left} of {total} messages still waiting (duplicates from channel reading, RESULTS finding 10, can leave a few)"
    print(f"\ncodeteam v2 smoke run '{name}': {int(time.time() - t0)}s")
    for what, ok, ev in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {what}: {ev}")
    print(f"  INFO  {info}")
    if not a.keep:
        subprocess.run([c2, "down", str(mpath), "--close"], env=ENV, capture_output=True)
    ok = all(c[1] for c in checks)
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)

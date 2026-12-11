import json
import os
import subprocess
import time
import tomllib
from pathlib import Path

from buildq.repo_root import ROOT
from buildq.watchdog.constants import RUNNER_JOBS, STALE_S, STATE, TELL_ORC_S
from buildq.watchdog.manifests import manifests
from buildq.watchdog.notify import notify
from buildq.watchdog.runner_problems import runner_problems
from buildq.watchdog.runs_from import runs_from
from buildq.watchdog.tell_orchestrator import tell_orchestrator


def check_teams():
    """Each running team's loop heartbeat and landing runners; a problem is notified once, when it starts."""
    try:
        state = json.loads(STATE.read_text())
    except (OSError, ValueError):
        state = {}
    now, seen = time.time(), {}
    told = state.get("told") if isinstance(state.get("told"), dict) else {}
    told = {k: t for k, t in told.items() if now - t < TELL_ORC_S}
    for m in manifests():
        checkout, manifest = runs_from(m.stem) or (ROOT, m)
        try:
            cfg = tomllib.loads(manifest.read_text())
        except (OSError, ValueError):
            continue
        root = Path(os.path.expanduser(cfg.get("worktree_root") or f"~/devlop/team-{m.stem}"))
        v2 = root / "team" / "v2"
        if not (v2 / "up").exists() or (v2 / "down").exists() or (root / "team" / "HALTED").exists():
            continue
        problems = []
        hb = v2 / "heartbeat"
        age = now - hb.stat().st_mtime if hb.exists() else None
        if age is None or age > STALE_S:
            problems.append(f"loop heartbeat {'missing' if age is None else f'{age / 60:.0f} min old'}")
            subprocess.run([str(checkout / "v2" / "bin" / "codeteam2"), "ensure-loop", str(manifest)],
                           capture_output=True, timeout=120, env=dict(os.environ, HERDR_SESSION="codeteam"))
        if (cfg.get("land") or {}).get("enabled"):
            # Runner labels end in the resolved manifest's stem, as land names them; manifests() rows are resolved.
            problems.extend(runner_problems(m.stem))
        for p in problems:
            key = f"{m.stem}: {p.split(' ')[0]} {p.split(' ')[1]}"
            seen[key] = state.get(key, now)
            if key not in state:
                notify(f"codeteam watchdog: {m.stem}", p)
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {m.stem}: {p}", flush=True)
                if p.split(" ")[0] in RUNNER_JOBS and key not in told:
                    told[key] = now
                    tell_orchestrator(checkout, manifest, root, m.stem, p)
    if told:
        seen["told"] = told
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(seen))

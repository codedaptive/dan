import json
from pathlib import Path

from dan.buildq.watchdog.constants import RUNNER_JOBS, STALE_S, TELL_ORC_S
from dan.buildq.watchdog.manifests import manifests
from dan.buildq.watchdog.runner_problems import runner_problems
from dan.buildq.watchdog.runs_from import runs_from
from dan.buildq.watchdog.tell_orchestrator import tell_orchestrator
from dan.manifest import reader
from dan.model.old_stored_names import OLD_STORED
from dan.paths.program_name import program_name
from dan.timefmt.stamp import Stamp, stamp


def check_teams(ports):
    """Each running team's loop heartbeat and landing runners; a problem is notified once, when it starts."""
    state_file = ports.root / "run" / "watchdog.json"
    try:
        state = json.loads(ports.files.read_text(state_file))
    except (OSError, ValueError):
        state = {}
    now, seen = ports.clock.now(), {}
    told = state.get("told") if isinstance(state.get("told"), dict) else {}
    told = {k: t for k, t in told.items() if now - t < TELL_ORC_S}
    for m in manifests(ports):
        checkout, manifest = runs_from(ports, m.stem) or (ports.root, m)
        try:
            cfg = ports.files.read_manifest(manifest)
        except (OSError, ValueError):
            continue
        root = Path(ports.expand(reader.landing_root(cfg, m.stem)))
        v2 = root / "team" / "v2"
        if not ports.files.exists(v2 / "up") or ports.files.exists(v2 / "down") or ports.files.exists(root / "team" / "HALTED"):
            continue
        problems = []
        hb = v2 / "heartbeat"
        age = now - ports.files.info(hb).mtime if ports.files.exists(hb) else None
        if age is None or age > STALE_S:
            problems.append(f"loop heartbeat {'missing' if age is None else f'{age / 60:.0f} min old'}")
            session = cfg["v2"].get("herdr_session", OLD_STORED.session) if isinstance(cfg.get("v2"), dict) else OLD_STORED.session
            ports.proc.run([str(checkout / "v2" / "bin" / "codeteam2"), "ensure-loop", str(manifest)],
                           timeout=120, env=dict(ports.env, HERDR_SESSION=session))
        if isinstance(cfg.get("land"), dict) and cfg["land"].get("enabled"):
            problems.extend(runner_problems(ports, m.stem))
        for p in problems:
            key = f"{m.stem}: {p.split(' ')[0]} {p.split(' ')[1]}"
            seen[key] = state.get(key, now)
            if key not in state:
                ports.panes.notify(f"{program_name('codeteam-watchdog')}: {m.stem}", p, detached=True)
                print(f"{stamp(ports.clock.now(), Stamp.LOG)} {m.stem}: {p}", flush=True)
                if p.split(" ")[0] in RUNNER_JOBS and key not in told:
                    told[key] = now
                    tell_orchestrator(ports, checkout, manifest, root, m.stem, p)
    if told:
        seen["told"] = told
    ports.files.ensure_folder(state_file.parent)
    ports.files.write_atomic(state_file, json.dumps(seen))

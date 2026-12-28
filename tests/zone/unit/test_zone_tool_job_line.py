# codechi:test zut
import json

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_job_cancel import cmd_job_cancel
from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.job_line import job_line

LINE = "T1 dev done team-moot s1 /x cost=1 done exit 0"


@pytest.mark.parametrize("extra,expected", [
    ({"guarantee": "team"}, LINE + " guarantee=team"),
    ({}, LINE),
    ({"guarantee": ""}, LINE),
    ({"exit": -9, "exit_reason": "killed by SIGKILL"},
     "T1 dev done team-moot s1 /x cost=1 done exit -9 (killed by SIGKILL)"),
])
def test_job_line(zone_ports, extra, expected):
    job = {"ticket": "T1", "class": "dev", "state": "done", "team": "team-moot", "session": "s1",
           "worktree": "/x", "cost": 1, "exit": 0, **extra}
    assert job_line(job, ports=zone_ports) == expected


@pytest.mark.parametrize("state,kind,extra,line,written,signalled", [
    ("queued", "run", {}, "T: cancelled\n",
     {"state": "broken", "stopped": 42.0, "reason": "cancelled", "exit": "unknown", "exit_reason": "cancelled"}, None),
    ("running", "run", {}, "T: stopping (stop written, no signal sent; the runner settles it)\n",
     {"state": "running", "stopped": 42.0, "reason": "cancelled"}, None),
    ("running", "run", {"started": 1600000000}, "T: stopping (SIGTERM sent; the runner settles it)\n",
     {"state": "running", "stopped": 42.0, "reason": "cancelled"}, 15),
    pytest.param("running", "run", {"started": 1600000000, "ps_fails": True},
                 "T: stopping (SIGTERM sent; the runner settles it)\n",
                 {"state": "running", "stopped": 42.0, "reason": "cancelled"}, 15, id="ps-fails"),
    pytest.param("running", "run", {"started": 1600000000, "claim": True},
                 "T: stopping (SIGTERM sent; the runner settles it)\n",
                 {"state": "running", "stopped": 42.0, "reason": "cancelled"}, 15, id="runner-marker"),
    pytest.param("queued", "run", {"claim": True},
                 "T: cancelled (it held a claim; a run here, if one started, stops itself)\n",
                 {"state": "broken", "stopped": 42.0, "reason": "cancelled", "exit": "unknown", "exit_reason": "cancelled"},
                 None, id="queued-marker"),
    ("running", "run", {"fallback": True, "pid_stamp": 1600000000},
     "T: stopping (stop written, no signal sent; the fallback run settles it)\n",
     {"state": "running", "stopped": 42.0, "reason": "cancelled"}, None),
    ("running", "run", {"fallback": True},
     "T: stopping (stop written, no signal sent; the fallback run settles it)\n",
     {"state": "running", "stopped": 42.0, "reason": "cancelled"}, None),
    ("running", "run", {"started": 1599999000}, "T: stopping (stop written, no signal sent; the runner settles it)\n",
     {"state": "running", "stopped": 42.0, "reason": "cancelled"}, None),
    ("running", "run", {"pid": 99999}, "T: stopping (stop written, no signal sent; the runner settles it)\n",
     {"state": "running", "stopped": 42.0, "reason": "cancelled"}, None),
    ("running", "run", {"pid": None}, "T: stopping (stop written, no signal sent; the runner settles it)\n",
     {"state": "running", "stopped": 42.0, "reason": "cancelled"}, None),
    ("running", "run", {"stopped": 7.0, "reason": "hung"}, "T: already stopping; left as it is\n",
     {"state": "running", "stopped": 7.0, "reason": "hung"}, None),
    ("running", "slot", {}, "T: a running slot job cannot be stopped by job cancel; left as it is\n",
     {"state": "running", "stopped": None, "reason": None}, None),
])
def test_job_cancel(zone_ports, tmp_path, capsys, monkeypatch, state, kind, extra, line, written, signalled):
    zone_ports.proc.programs["build"] = lambda call: (3600, Result(0))
    pid = zone_ports.proc.spawn_detached(["build"])
    zone_ports.clock.sleep(42)
    zone_ports.env[env_name("CODETEAM_QUEUE_DIR")] = str(tmp_path)
    if extra.get("claim"):
        zone_ports.files.ensure_folder(tmp_path)
        zone_ports.files.write(job_claim_marker(tmp_path, "T"), "claim")
    if extra.get("ps_fails"):
        def kill_tree(root, sig):
            zone_ports.proc.signal(root, sig)
        monkeypatch.setattr(zone_ports.proc, "kill_tree", kill_tree)
    zone_ports.rules.store_job(zone_ports, tmp_path, "T", {
        "ticket": "T", "kind": kind, "class": "dev", "state": state, "submitted": 1, "key": "k", "command": [],
        "worktree": "/scratch", "test_flags": [], "record": None, "env": {}, "pid": pid,
        **{k: v for k, v in extra.items() if k not in ("claim", "ps_fails")}})
    assert cmd_job_cancel(["T"], ports=zone_ports) == 0
    assert capsys.readouterr().out == line
    saved = json.loads(zone_ports.files.read_text(tmp_path / "T.json"))
    assert {k: saved.get(k) for k in written} == written
    assert zone_ports.proc.processes[pid].exit_signal == signalled

# codechi:test zit
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name


@pytest.mark.parametrize("case,code,with_record", [
    pytest.param("deadline", 4, True, id="deadline-record"),
    pytest.param("late-grant", 4, True, id="late-grant-record"),
    pytest.param("never-alive", 7, True, id="admission-fault-record"),
    pytest.param("refused", 2, True, id="refused-record"),
    pytest.param("unknown-after", 2, True, id="unknown-after-record"),
    pytest.param("unknown-before", 2, True, id="unknown-before-record"),
    pytest.param("repeated-record", 2, True, id="repeated-record"),
    pytest.param("valueless-deadline", 2, True, id="valueless-deadline-record"),
    pytest.param("bad-deadline", 2, True, id="bad-deadline-record"),
    pytest.param("no-separator", 2, True, id="no-separator"),
    pytest.param("deadline", 4, False, id="deadline-no-record"),
    pytest.param("record-as-deadline-value", 2, False, id="record-as-deadline-value"),
])
def test_always_exec_record_on_refusal(ports, world, tmp_path, case, code, with_record):
    from dan.buildq.slot.always_exec import always_exec
    from dan.buildq.slot.always_refused import AlwaysRefused

    tool = tmp_path / "tools" / "custom-tool"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    if case in ("deadline", "late-grant"):
        world.files.lock(world.q / ".runner.lock")
        world.write(world.beat, {"beat": ports.clock.now()})
        if case == "late-grant":
            def grant():
                path, = world.files.glob(world.q, "*.json")
                job = world.read(path.stem)
                world.write(path, job | {"state": "running", "started": job["submitted"] + 10})

            ports.clock.call_later(.1, grant)
    elif case == "never-alive":
        ports.env.update({env_name("CODETEAM_BUILDQ_LAUNCH"): "dead",
                          env_name("CODETEAM_BUILDQ_START_WAIT"): ".3"})
        ports.proc.programs["dead"] = lambda call: (0, Result(0))
    record = tmp_path / "record.json"
    other_record = tmp_path / "other-record.json"
    bad_calls = {
        "unknown-after": ["--record", str(record), "--bogus", "--", "custom-tool"],
        "unknown-before": ["--bogus", "--record", str(record), "--", "custom-tool"],
        "repeated-record": ["--record", str(record), "--record", str(other_record), "--", "custom-tool"],
        "valueless-deadline": ["--record", str(record), "--deadline", "--", "custom-tool"],
        "bad-deadline": ["--record", str(record), "--deadline", "no", "--", "custom-tool"],
        "no-separator": ["--record", str(record), "custom-tool"],
        "record-as-deadline-value": ["--deadline", "--record", str(record), "custom-tool"],
    }
    args = (["--record", str(record)] if with_record else [])
    if case in ("deadline", "late-grant"):
        args += ["--deadline", ".2"]
    args += ["--", "cargo", "build"] if case == "refused" else ["--", "custom-tool", "arg"]
    with pytest.raises(AlwaysRefused) as refused:
        always_exec(ports, bad_calls.get(case, args))
    assert refused.value.code == code
    jobs = world.files.glob(world.q, "*.json")
    assert len(jobs) == (0 if case == "refused" or case in bad_calls else 1)
    assert not ports.files.exists(other_record)
    if not with_record:
        assert world.files.glob(tmp_path, "*.json") == []
        return
    assert ports.files.exists(record)
    saved = json.loads(ports.files.read_text(record))
    assert set(saved) == {"ticket", "inherited", "submitted", "started", "finished", "waited_s", "ran_s", "exit"}
    assert saved["inherited"] is False and saved["exit"] == code
    assert saved["started"] is None and saved["ran_s"] is None
    if case == "refused" or case in bad_calls:
        assert all(saved[key] is None for key in ("ticket", "submitted", "finished", "waited_s"))
    else:
        path, = jobs
        job = world.read(path.stem)
        assert job["state"] == "broken"
        assert saved["ticket"] == path.stem
        assert isinstance(saved["submitted"], (int, float)) and isinstance(saved["finished"], (int, float))
        assert saved["submitted"] == job["submitted"] and saved["finished"] == job["finished"]
        assert isinstance(saved["waited_s"], (int, float)) and saved["waited_s"] >= 0
        assert saved["waited_s"] == pytest.approx(job["finished"] - job["submitted"])


@pytest.mark.parametrize("code,case", [
    pytest.param(3, "child", id="child-exit-3-record"),
    pytest.param(7, "reaped", id="reaped-always-record"),
    pytest.param(7, "wall-time", id="wall-time-always-record"),
])
def test_run_tool_entry_record(tmp_path, code, case):
    root = Path(__file__).resolve().parents[4]
    queue = tmp_path / "queue"
    queue.mkdir()
    job = queue / "ticket-1.json"
    job.write_text(json.dumps({"ticket": "ticket-1", "kind": "slot", "state": "running", "env": {},
                               "always": case != "child", "requeued": 0,
                               "submitted": 1700000000.0, "started": 1700000006.25}))
    record = tmp_path / "record.json"
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": os.pathsep.join((str(root / "bin"), str(root / "lib"))),
           env_name("CODETEAM_QUEUE_DIR"): str(queue)}
    command = ["/bin/sh", "-c", f"exit {code}"]
    if case != "child":
        script = tmp_path / "reap.py"
        update = ("job.update(state='queued', started=None, first_started=1700000006.25, requeued=1)\n"
                  if case == "reaped" else
                  "job.update(state='broken', fault='wall-time', exit=-9, finished=1700000020.0)\n")
        script.write_text("import json, sys\nfrom pathlib import Path\n"
                          "path = Path(sys.argv[1])\njob = json.loads(path.read_text())\n"
                          + update + "path.write_text(json.dumps(job))\nsys.exit(3)\n")
        command = ["/bin/sh", "-c", 'exec "$1" "$2" "$3"', "reap", sys.executable, str(script), str(job)]
    result = subprocess.run([sys.executable, str(root / "bin/buildq/slot/run_tool.py"), str(job),
                             "--record", str(record), *command],
                            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=10)
    assert result.returncode == code
    assert result.stdout == ""
    if case != "child":
        assert len(result.stderr.splitlines()) == 1
        assert result.stderr.startswith("ccdan slot:")
        if case == "wall-time":
            assert "wall time" in result.stderr
    else:
        assert result.stderr == ""
    saved = json.loads(record.read_text())
    assert set(saved) == {"ticket", "inherited", "submitted", "started", "finished", "waited_s", "ran_s", "exit"}
    assert saved["ticket"] == "ticket-1" and saved["inherited"] is False and saved["exit"] == code
    assert saved["submitted"] == 1700000000.0 and saved["started"] == 1700000006.25
    assert saved["waited_s"] == 6.25
    assert isinstance(saved["ran_s"], (int, float)) and saved["ran_s"] >= 0
    assert saved["finished"] == json.loads(job.read_text())["finished"]
    if case == "wall-time":
        assert saved["finished"] == 1700000020.0
    assert saved["ran_s"] == pytest.approx(saved["finished"] - 1700000006.25)


@pytest.mark.parametrize("code,stale_buildq", [
    pytest.param(3, False, id="inherited-child-exit-3-record"),
    pytest.param(3, True, id="inherited-slot-after-stale-buildq"),
])
def test_always_entry_inherited_record(tmp_path, code, stale_buildq):
    root = Path(__file__).resolve().parents[4]
    queue = tmp_path / "queue"
    queue.mkdir()
    (queue / "parent.json").write_text(json.dumps({"kind": "slot", "state": "running", "pid": os.getpid(),
                                                   "submitted": time.time()}))
    record = tmp_path / "record.json"
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": str(root / "lib"), env_name("CODETEAM_QUEUE_DIR"): str(queue),
           env_name("CODETEAM_SLOT_TICKET"): "parent"}
    if stale_buildq:
        env[env_name("CODETEAM_BUILDQ_TICKET")] = "missing"
    result = subprocess.run([sys.executable, str(root / "bin/codeteam-slot"), "--always", "--record", str(record),
                             "--", "/bin/sh", "-c", f"exit {code}"], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == code
    assert result.stdout == "" and result.stderr == ""
    saved = json.loads(record.read_text())
    assert set(saved) == {"ticket", "inherited", "submitted", "started", "finished", "waited_s", "ran_s", "exit"}
    assert saved["ticket"] == "parent" and saved["inherited"] is True and saved["exit"] == code
    assert saved["submitted"] is None and saved["waited_s"] == 0
    assert isinstance(saved["started"], (int, float)) and isinstance(saved["finished"], (int, float))
    assert isinstance(saved["ran_s"], (int, float)) and saved["ran_s"] >= 0
    assert saved["ran_s"] == pytest.approx(saved["finished"] - saved["started"])
    assert sorted(path.name for path in queue.glob("*.json")) == ["parent.json"]

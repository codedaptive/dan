# codechi:test zit
import glob
import json
import os
import platform
import resource
import secrets
import shlex
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import fields

import pytest
from dan.adapters.ccjin import Ccjin
from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.paths.env_name import env_name
from dan.program.zone import ROOT, LocalZone
from dan.program.zone_rules import ZoneRules
from dan.zone.claim_fallback import claim_fallback
from dan.zone.cmd_job_cancel import cmd_job_cancel
from dan.zone.new_job import new_job
from dan.zone.ports import Ports, ZoneContext
from dan.zone.run_here import fallback_child


def test_fallback_cancel_stops_process_tree(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    queue = tmp_path / "queue"
    queue.mkdir()
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
           env_name("CODETEAM_QUEUE_DIR"): str(queue), env_name("CODETEAM_BUILDQ_TICK"): "0.1"}
    subprocess.run(["git", "init", "-q", str(root)], env=env, check=True)
    (root / "jin.toml").write_text("")
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    ting = tmp_path / "ting"
    ting.write_text('#!/bin/sh\n[ "$#" -eq 1 ] && [ "$1" = sync ]\n')
    ting.chmod(0o755)
    env[env_name("CODETEAM_CCTING")] = str(ting)
    files = LocalFiles()
    local = LocalZone(files, SystemClock(), ZoneRules(files), env, root, ROOT, tmp_path,
                      os.getuid(), os.getpid(), os.cpu_count(), platform.system(),
                      lambda: os.getloadavg()[0], lambda: resource.getrusage(resource.RUSAGE_CHILDREN),
                      lambda path: str(path).replace("~", str(tmp_path), 1), shutil.which,
                      lambda base, pattern: glob.glob(pattern, root_dir=base), secrets.token_hex,
                      str(ROOT / "bin/zone-fallback"), platform.node())
    pid_file = tmp_path / "pid"
    grandchild_file = tmp_path / "grandchild"
    finished = tmp_path / "finished"
    script = tmp_path / "test-command"
    script.write_text("#!/bin/sh\nsleep 20 &\n"
                      f"echo $! > {shlex.quote(str(grandchild_file))}\n"
                      f"echo $$ > {shlex.quote(str(pid_file))}\n"
                      f"wait\ntouch {shlex.quote(str(finished))}\nexit 0\n")
    script.chmod(0o755)
    local.jin = Ccjin(local.proc, str(script))
    p = Ports(**{f.name: getattr(local, f.name) for f in fields(ZoneContext)},
              proc=local.proc, git=local.git, wuji_git=local.wuji_git,
              guarded_git=local.guarded_git, jin=local.jin, wuji=local.wuji,
              launchd=local.launchd, tree_cpu=local.tree_cpu, build_jobs=local.build_jobs,
              request_changes=local.request_changes, job_pid_alive=local.job_pid_alive)
    args = ["--", str(script)]
    job = new_job(root, {"class": "dev", "key": "", "cmd": [str(script)], "flags": [], "wait": None}, ports=p)
    ticket = job["ticket"]
    (queue / f"{ticket}.json").write_text(json.dumps(job))
    assert claim_fallback(queue, ticket, "queue unavailable", root / ".test-record.json", ports=p) is True
    cancellation = []

    def cancel_when_started():
        deadline = time.monotonic() + 15
        while not pid_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        if pid_file.exists():
            cancellation.append(cmd_job_cancel([ticket], ports=p))

    thread = threading.Thread(target=cancel_when_started)
    thread.start()
    try:
        p.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
        rc = fallback_child(str(queue), ticket, args, ports=p)
        thread.join(16)
        assert cancellation == [0]
        assert rc == -15
        for path in (pid_file, grandchild_file):
            pid = int(path.read_text())
            deadline = time.monotonic() + 5
            while True:
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    break
                assert time.monotonic() < deadline, f"process {pid} remains alive"
                time.sleep(0.05)
        assert not finished.exists()
        saved = json.loads((queue / f"{ticket}.json").read_text())
        assert saved["state"] == "broken"
        assert saved["reason"] == "cancelled"
    finally:
        thread.join(16)
        for path in (pid_file, grandchild_file):
            if path.exists():
                try:
                    os.kill(int(path.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass

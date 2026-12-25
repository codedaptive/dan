# codechi:test zit
import json

import pytest

from dan.buildq.runner.build_jobs import build_jobs
from dan.buildq.runner.load_config import load_config
from dan.buildq.runner.runner import Runner
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.buildq import job


@pytest.mark.parametrize("cls, kind, config, budget_env, ratios, expected", [
    pytest.param("full", "run", "budget = 6\n", None, (), 6, id="full-no-history"),
    pytest.param("land", "run", "budget = 6\nland_jobs = 10\n", None, (), 10, id="land-floor"),
    pytest.param("dev", "run", "budget = 6\n", None, (2, 3, 5), 4, id="dev-history"),
    pytest.param("full", "run", "", "4", (), 8, id="budget-from-env"),
    pytest.param("dev", "slot", "budget = 6\nslot_cost = 2\n", None, (), 3, id="slot"),
    pytest.param(None, None, "budget = 2\n", None, (), 4, id="unticketed"),
])
def test_build_jobs_matches_runner(ports, tmp_path, cls, kind, config, budget_env, ratios, expected):
    q = tmp_path / "queue"
    conf = q.parent / "queue.toml"
    ports.files.ensure_folder(q)
    ports.files.write_text(conf, config)
    if budget_env is not None:
        ports.env[env_name("CODETEAM_BUILD_BUDGET")] = budget_env
    value = None
    if cls is not None:
        value = job("T", tool="zone-tool", kind=kind, **{"class": cls})
        del value["cost"]
        ports.files.write_atomic(q / "T.json", json.dumps(value))
        history = [dict(hkey=value["key"], **{"class": cls}, cpu_seconds=ratio,
                        wall_seconds=1, finished=i) for i, ratio in enumerate(ratios)]
        if history:
            ports.files.write_text(q.parent / "queue-history.jsonl",
                                   "".join(json.dumps(row) + "\n" for row in history))
    assert build_jobs(ports, q, value, 8) == expected
    if kind == "run":
        ports.proc.programs["zone-tool"] = lambda call: (0, Result(0))
        runner = Runner(ports, q, conf)
        runner.jobs = {"T": value}
        runner.price_queued(load_config(ports, conf))
        runner.start(runner.jobs["T"])
        saved = json.loads(ports.files.read_text(q / "T.json"))
        assert saved["pid"] is not None
        child_env = ports.proc.processes[saved["pid"]].invocation.env
        assert child_env[env_name("CODETEAM_BUILD_JOBS")] == str(expected)
